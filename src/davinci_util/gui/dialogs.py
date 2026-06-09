"""Custom dialogs: YouTube download options and Settings (tool paths + workers)."""
from __future__ import annotations

from dataclasses import replace

from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel,
    QLineEdit, QSpinBox, QVBoxLayout,
)

from ..codecs import MP4_PRESETS
from ..config import Config


class YoutubeDialog(QDialog):
    """URL + 'audio only' checkbox (spec point 7)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("YouTube Download")
        self.setMinimumWidth(420)

        self.url = QLineEdit()
        self.url.setPlaceholderText("https://www.youtube.com/watch?v=…")
        self.audio_only = QCheckBox("Audio only (.wav)")
        self.audio_only.setChecked(True)

        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("URL"))
        lay.addWidget(self.url)
        lay.addWidget(self.audio_only)

        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def values(self) -> tuple[str, bool]:
        return self.url.text().strip(), self.audio_only.isChecked()


class SettingsDialog(QDialog):
    """Edit external tool paths + proxy worker count (portability/reversibility)."""

    def __init__(self, cfg: Config, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setMinimumWidth(480)
        self._cfg = cfg

        self.ffmpeg = QLineEdit(cfg.ffmpeg)
        self.ffprobe = QLineEdit(cfg.ffprobe)
        self.yt_dlp = QLineEdit(cfg.yt_dlp)
        self.subsai = QLineEdit(cfg.subsai)
        self.jobs = QSpinBox()
        self.jobs.setRange(1, 16)
        self.jobs.setValue(cfg.jobs)
        self.mp4_preset = QComboBox()
        self.mp4_preset.addItems(MP4_PRESETS)
        self.mp4_preset.setCurrentText(cfg.mp4_preset)

        form = QFormLayout()
        form.addRow("ffmpeg", self.ffmpeg)
        form.addRow("ffprobe", self.ffprobe)
        form.addRow("yt-dlp", self.yt_dlp)
        form.addRow("subsai", self.subsai)
        form.addRow("proxy workers", self.jobs)
        form.addRow("mp4 preset", self.mp4_preset)

        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)

        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(QLabel("Bare names are looked up on PATH; absolute paths are used as-is."))
        lay.addWidget(bb)

    def result_config(self) -> Config:
        return replace(
            self._cfg,
            ffmpeg=self.ffmpeg.text().strip() or "ffmpeg",
            ffprobe=self.ffprobe.text().strip() or "ffprobe",
            yt_dlp=self.yt_dlp.text().strip() or "yt-dlp",
            subsai=self.subsai.text().strip() or "subsai",
            jobs=self.jobs.value(),
            mp4_preset=self.mp4_preset.currentText(),
        )
