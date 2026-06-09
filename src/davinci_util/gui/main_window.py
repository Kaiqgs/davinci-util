"""Main window: project lifecycle, menu, tool actions, log + health docks.

Owns the single JobRunner / ProjectWatcher / Config and hands them to the proxy
panel. The whole UI is disabled until a project folder is chosen (spec point 1);
opening one creates in_video/ + out_video/ (point 4) and starts the watcher.
"""
from __future__ import annotations

import shutil
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QDockWidget, QFileDialog, QGroupBox, QHBoxLayout, QMainWindow,
    QMessageBox, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget,
)

from ..commands import mp4, srt, ytdl
from ..config import Config
from ..project import Project
from .dialogs import SettingsDialog, YoutubeDialog
from .health_panel import HealthPanel
from .proxy_panel import ProxyPanel
from .runner import JobRunner
from .watcher import ProjectWatcher


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("davinci-util")
        self.resize(960, 640)

        self.cfg = Config.load()
        self.project: Project | None = None
        self.runner = JobRunner(self.cfg.jobs)
        self.watcher = ProjectWatcher()
        self._tool_jobs: dict[int, dict] = {}  # jid -> metadata for non-proxy jobs

        self._build_ui()
        self._wire()
        self._set_enabled(False)

    # --- construction ---

    def _build_ui(self) -> None:
        menu = self.menuBar().addMenu("&Project")
        self.act_open = menu.addAction("Open Project…", self.open_project)
        self.act_open.setShortcut("Ctrl+O")
        self.act_close = menu.addAction("Close Project", self.close_project)
        menu.addSeparator()
        menu.addAction("Settings…", self.open_settings)
        menu.addSeparator()
        menu.addAction("Quit", self.close).setShortcut("Ctrl+Q")

        central = QWidget()
        col = QVBoxLayout(central)
        self.proxy_panel = ProxyPanel(self.runner, self.cfg)
        col.addWidget(self.proxy_panel, 1)

        self.tools = QGroupBox("Tools")
        row = QHBoxLayout(self.tools)
        self.btn_srt = QPushButton("Generate SRT…")
        self.btn_mp4 = QPushButton("Export MP4…")
        self.btn_yt = QPushButton("YouTube Download…")
        row.addWidget(self.btn_srt)
        row.addWidget(self.btn_mp4)
        row.addWidget(self.btn_yt)
        row.addStretch(1)
        col.addWidget(self.tools)
        self.setCentralWidget(central)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        log_dock = QDockWidget("Log", self)
        log_dock.setWidget(self.log)
        self.addDockWidget(Qt.BottomDockWidgetArea, log_dock)

        self.health_panel = HealthPanel(self.cfg)
        health_dock = QDockWidget("Health", self)
        health_dock.setWidget(self.health_panel)
        self.addDockWidget(Qt.RightDockWidgetArea, health_dock)

        self.statusBar().showMessage("No project — open one to begin.")

    def _wire(self) -> None:
        self.btn_srt.clicked.connect(self.do_srt)
        self.btn_mp4.clicked.connect(self.do_mp4)
        self.btn_yt.clicked.connect(self.do_youtube)
        self.runner.started.connect(self._on_started)
        self.runner.progress.connect(self._on_progress)
        self.runner.finished.connect(self._on_finished)
        self.runner.log.connect(lambda _jid, text: self._log(text))
        self.watcher.changed.connect(self.proxy_panel.reconcile)

    # --- project lifecycle ---

    def prompt_open_if_needed(self) -> None:
        if self.project is None:
            self.open_project()

    def open_project(self) -> None:
        start = str(self.project.root if self.project else Path.home())
        chosen = QFileDialog.getExistingDirectory(self, "Select project folder", start)
        if chosen:
            self.set_project(Path(chosen))

    def set_project(self, root: Path) -> None:
        self.project = Project(root)
        self.project.ensure()
        self.proxy_panel.set_project(self.project)
        self.watcher.watch(self.project.in_dir, self.project.out_dir)
        self.setWindowTitle(f"davinci-util — {root.name}")
        self.statusBar().showMessage(str(root))
        self._set_enabled(True)
        self._log(f"project: {root}")

    def close_project(self) -> None:
        self.watcher.stop()
        self.project = None
        self.proxy_panel.set_project(None)
        self.setWindowTitle("davinci-util")
        self.statusBar().showMessage("No project — open one to begin.")
        self._set_enabled(False)

    def open_settings(self) -> None:
        dlg = SettingsDialog(self.cfg, self)
        if dlg.exec() != QDialog.Accepted:
            return
        self.cfg = dlg.result_config()
        self.cfg.save()
        self.runner.set_max_concurrent(self.cfg.jobs)
        self.proxy_panel.set_config(self.cfg)
        self.health_panel.set_config(self.cfg)
        self.health_panel.refresh()
        self._log("settings saved")

    # --- tools (spec points 6, 7) ---

    def do_srt(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self, "Select video(s) for subtitles", self._dialog_dir())
        for f in files:
            src = Path(f)
            dest, _ = QFileDialog.getSaveFileName(
                self, f"Save .srt for {src.name}",
                str(src.with_suffix(".srt")), "SubRip (*.srt)")
            jid = self.runner.submit(srt.job_for(src, self.cfg))
            self._tool_jobs[jid] = {
                "kind": "srt", "label": src.name,
                "produced": src.with_suffix(".srt"),
                "dest": Path(dest) if dest else None,
            }

    def do_mp4(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self, "Select video(s) to export as mp4", self._dialog_dir())
        if not files:
            return
        paths = [Path(f) for f in files]
        if len(paths) == 1:
            dest, _ = QFileDialog.getSaveFileName(
                self, "Save mp4 as", str(paths[0].with_suffix(".mp4")), "MP4 (*.mp4)")
            if not dest:
                return
            targets = [(paths[0], Path(dest))]
        else:
            folder = QFileDialog.getExistingDirectory(
                self, "Select output folder for mp4s", self._dialog_dir())
            if not folder:
                return
            targets = [(p, Path(folder) / (p.stem + ".mp4")) for p in paths]
        for src, dst in targets:
            jid = self.runner.submit(mp4.job_for(src, dst, self.cfg))
            self._tool_jobs[jid] = {"kind": "mp4", "label": src.name, "dest": dst}

    def do_youtube(self) -> None:
        dlg = YoutubeDialog(self)
        if dlg.exec() != QDialog.Accepted:
            return
        raw, audio_only = dlg.values()
        url = ytdl.extract_url(raw)
        if not url:
            QMessageBox.warning(
                self, "YouTube",
                f"No http(s):// URL found in:\n{raw!r}\n\nPaste only the video link.")
            return
        ext = "wav" if audio_only else "mp4"
        suggested = str(Path(self._dialog_dir()) / f"download.{ext}")
        dest, _ = QFileDialog.getSaveFileName(self, "Save download as", suggested)
        if not dest:
            return
        template = str(Path(dest).with_suffix("")) + ".%(ext)s"
        jid = self.runner.submit(ytdl.job_for(url, audio_only, template, self.cfg))
        self._tool_jobs[jid] = {"kind": "youtube", "label": url, "dest": Path(dest)}

    # --- runner feedback for tool jobs ---

    def _on_started(self, jid: int) -> None:
        meta = self._tool_jobs.get(jid)
        if meta is not None:
            self.statusBar().showMessage(f"{meta['kind']}: {meta['label']} …")
            self._log(f"start {meta['kind']}: {meta['label']}")

    def _on_progress(self, jid: int, frac: float) -> None:
        meta = self._tool_jobs.get(jid)
        if meta is not None:
            self.statusBar().showMessage(f"{meta['kind']}: {meta['label']} — {int(frac * 100)}%")

    def _on_finished(self, jid: int, ok: bool, msg: str) -> None:
        meta = self._tool_jobs.pop(jid, None)
        if meta is None:
            return  # proxy job — handled by the panel
        if not ok:
            self._log(f"error {meta['kind']}: {meta['label']}: {msg}")
            self.statusBar().showMessage(f"{meta['label']} failed")
            return
        if meta["kind"] == "srt":
            self._finish_srt(meta)
        else:
            self._log(f"{meta['kind']} done: {meta['dest']}")
        self.statusBar().showMessage(f"{meta['label']} done")

    def _finish_srt(self, meta: dict) -> None:
        produced, dest = meta["produced"], meta["dest"]
        if dest and produced.exists() and produced != dest:
            try:
                shutil.move(str(produced), str(dest))
                self._log(f"srt saved: {dest}")
            except OSError as e:
                self._log(f"srt move failed: {e}")
        else:
            self._log(f"srt done: {produced}")

    # --- helpers ---

    def _dialog_dir(self) -> str:
        return str(self.project.root) if self.project else str(Path.home())

    def _set_enabled(self, on: bool) -> None:
        self.proxy_panel.setEnabled(on)
        self.tools.setEnabled(on)
        self.act_close.setEnabled(on)

    def _log(self, text: str) -> None:
        self.log.appendPlainText(text)

    def closeEvent(self, event) -> None:
        self.watcher.stop()
        super().closeEvent(event)
