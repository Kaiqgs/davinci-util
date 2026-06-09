"""Proxy section: one row per input clip with live status + force controls.

Rows are keyed by source path and reconciled against disk scans, so watchdog-driven
refreshes never destroy a row that is mid-encode. Runtime states (queued/proxying/
error) are overlaid here; on-disk truth (missing/synced/stale) comes from Project.scan.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QGroupBox, QHBoxLayout, QLabel, QProgressBar, QPushButton, QScrollArea,
    QSpinBox, QVBoxLayout, QWidget,
)

from ..commands import proxy
from ..config import Config
from ..project import Project, ProxyItem, ProxyState

_COLORS = {
    "missing": "#9e9e9e",
    "stale": "#ef6c00",
    "synced": "#2e7d32",
    "queued": "#1565c0",
    "proxying": "#1565c0",
    "error": "#c62828",
}


class ProxyRow(QWidget):
    forced = Signal(Path)  # user asked to (re)proxy this source

    def __init__(self, item: ProxyItem, parent=None):
        super().__init__(parent)
        self.src = item.src

        self._name = QLabel(item.src.name)
        self._name.setMinimumWidth(220)
        self._status = QLabel()
        self._status.setMinimumWidth(80)
        self._bar = QProgressBar()
        self._bar.setRange(0, 100)
        self._bar.setTextVisible(False)
        self._bar.setFixedWidth(160)
        self._btn = QPushButton("Force")
        self._btn.clicked.connect(lambda: self.forced.emit(self.src))

        h = QHBoxLayout(self)
        h.setContentsMargins(4, 2, 4, 2)
        h.addWidget(self._name, 1)
        h.addWidget(self._bar)
        h.addWidget(self._status)
        h.addWidget(self._btn)

        self.set_item(item)

    def _show(self, key: str, text: str | None = None) -> None:
        self._status.setText(text or key)
        self._status.setStyleSheet(f"color: {_COLORS[key]}; font-weight: bold;")

    def set_item(self, item: ProxyItem) -> None:
        """Render on-disk state (called when the row is idle)."""
        self.src = item.src
        self._show(item.state.value)
        self._bar.setValue(100 if item.state is ProxyState.SYNCED else 0)
        self._btn.setEnabled(True)
        self._btn.setText("Force" if item.state is ProxyState.SYNCED else "Proxy")

    def set_queued(self) -> None:
        self._show("queued")
        self._bar.setValue(0)
        self._btn.setEnabled(False)

    def set_proxying(self) -> None:
        self._show("proxying")
        self._btn.setEnabled(False)

    def set_progress(self, frac: float) -> None:
        self._bar.setValue(int(frac * 100))

    def set_done(self, ok: bool, msg: str) -> None:
        if ok:
            self._show("synced")
            self._bar.setValue(100)
        else:
            self._show("error", f"error: {msg}")
        self._btn.setEnabled(True)


class ProxyPanel(QGroupBox):
    def __init__(self, runner, cfg: Config, parent=None):
        super().__init__("Proxies — in_video/ → out_video/", parent)
        self._runner = runner
        self._cfg = cfg
        self._project: Project | None = None
        self._rows: dict[Path, ProxyRow] = {}
        self._items: dict[Path, ProxyItem] = {}
        self._jid_src: dict[int, Path] = {}

        self._build_ui()

        runner.started.connect(self._on_started)
        runner.progress.connect(self._on_progress)
        runner.finished.connect(self._on_finished)

    # --- ui ---

    def _build_ui(self) -> None:
        self._body = QVBoxLayout()
        self._body.setAlignment(Qt.AlignTop)
        host = QWidget()
        host.setLayout(self._body)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(host)

        self._btn_pending = QPushButton("Proxy missing + stale")
        self._btn_all = QPushButton("Force re-proxy all")
        self._btn_pending.clicked.connect(self.proxy_pending)
        self._btn_all.clicked.connect(self.force_all)

        self._workers = QSpinBox()
        self._workers.setRange(1, 16)
        self._workers.setValue(self._cfg.jobs)
        self._workers.valueChanged.connect(self._on_workers)

        bar = QHBoxLayout()
        bar.addWidget(self._btn_pending)
        bar.addWidget(self._btn_all)
        bar.addStretch(1)
        bar.addWidget(QLabel("workers"))
        bar.addWidget(self._workers)

        outer = QVBoxLayout(self)
        outer.addLayout(bar)
        outer.addWidget(scroll, 1)

    # --- project wiring ---

    def set_project(self, project: Project | None) -> None:
        self._project = project
        for src in list(self._rows):
            self._drop_row(src)
        self._items.clear()
        self._jid_src.clear()
        self.reconcile()

    def set_config(self, cfg: Config) -> None:
        self._cfg = cfg
        self._workers.blockSignals(True)
        self._workers.setValue(cfg.jobs)
        self._workers.blockSignals(False)

    def reconcile(self) -> None:
        """Re-scan disk and merge into rows without disturbing running jobs."""
        if self._project is None:
            self._relayout()
            return
        items = {it.src: it for it in self._project.scan()}
        self._items = items
        running = set(self._jid_src.values())

        for src in list(self._rows):
            if src not in items and src not in running:
                self._drop_row(src)

        for src, item in items.items():
            row = self._rows.get(src)
            if row is None:
                row = ProxyRow(item)
                row.forced.connect(lambda s=src: self._proxy(s, force=True))
                self._rows[src] = row
            elif src not in running:
                row.set_item(item)
        self._relayout()

    def _relayout(self) -> None:
        while self._body.count():
            self._body.takeAt(0)
        for src in sorted(self._rows, key=lambda p: p.name.lower()):
            row = self._rows[src]
            row.setParent(None)
            self._body.addWidget(row)

    def _drop_row(self, src: Path) -> None:
        row = self._rows.pop(src, None)
        if row is not None:
            row.setParent(None)
            row.deleteLater()

    # --- actions ---

    def proxy_pending(self) -> None:
        for src, item in self._items.items():
            if item.state is not ProxyState.SYNCED:
                self._proxy(src, force=False)

    def force_all(self) -> None:
        for src in self._items:
            self._proxy(src, force=True)

    def _proxy(self, src: Path, force: bool) -> None:
        item = self._items.get(src)
        if item is None or src in self._jid_src.values():
            return
        if not force and item.state is ProxyState.SYNCED:
            return
        self._project.ensure()  # out_video/ must exist before encode
        job = proxy.job_for(item.src, item.dst, self._cfg)
        jid = self._runner.submit(job)
        self._jid_src[jid] = src
        row = self._rows.get(src)
        if row is not None:
            row.set_queued()

    def _on_workers(self, n: int) -> None:
        self._cfg.jobs = n
        self._cfg.save()
        self._runner.set_max_concurrent(n)

    # --- runner signals (ignore ids that aren't ours) ---

    def _on_started(self, jid: int) -> None:
        src = self._jid_src.get(jid)
        row = self._rows.get(src) if src else None
        if row is not None:
            row.set_proxying()

    def _on_progress(self, jid: int, frac: float) -> None:
        src = self._jid_src.get(jid)
        row = self._rows.get(src) if src else None
        if row is not None:
            row.set_progress(frac)

    def _on_finished(self, jid: int, ok: bool, msg: str) -> None:
        src = self._jid_src.pop(jid, None)
        if src is None:
            return
        row = self._rows.get(src)
        if row is not None:
            row.set_done(ok, msg)
        if ok:
            self.reconcile()
