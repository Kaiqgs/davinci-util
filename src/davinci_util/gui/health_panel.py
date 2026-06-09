"""Health panel: live dependency status (mirrors cli.py `health`, spec point 8).

Read-only view over `commands.health.check`; refreshable from the Settings dialog
or its own button so a fixed tool path shows up immediately.
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

from ..commands import health
from ..config import Config

_OK = "#2e7d32"
_BAD = "#c62828"


class HealthPanel(QWidget):
    def __init__(self, cfg: Config, parent=None):
        super().__init__(parent)
        self._cfg = cfg
        self._rows = QVBoxLayout()
        self._rows.setContentsMargins(0, 0, 0, 0)

        btn = QPushButton("Re-check")
        btn.clicked.connect(self.refresh)

        outer = QVBoxLayout(self)
        outer.addLayout(self._rows)
        outer.addStretch(1)
        outer.addWidget(btn)
        self.refresh()

    def set_config(self, cfg: Config) -> None:
        self._cfg = cfg

    def refresh(self) -> None:
        while self._rows.count():
            item = self._rows.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        for dep in health.check(self._cfg):
            self._rows.addWidget(_dep_row(dep))


def _dep_row(dep: health.Dep) -> QWidget:
    row = QWidget()
    h = QHBoxLayout(row)
    h.setContentsMargins(0, 0, 0, 0)
    mark = QLabel("✓" if dep.ok else "✗")
    mark.setStyleSheet(f"color: {_OK if dep.ok else _BAD}; font-weight: bold;")
    name = QLabel(dep.name)
    name.setMinimumWidth(70)
    detail = QLabel(dep.detail)
    detail.setStyleSheet("color: gray;")
    h.addWidget(mark)
    h.addWidget(name)
    h.addWidget(detail, 1)
    return row
