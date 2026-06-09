"""Persisted app settings: external tool paths + proxy worker count.

Reversibility (Pragmatic Programmer): tool locations are configuration, never
hardcoded in logic. Defaults fall back to PATH lookup, so the app stays portable
across machines — the Settings dialog and Health panel both read/write this.
"""
from __future__ import annotations

import json
import shutil
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from platformdirs import user_config_path

from .codecs import MP4_PRESET_DEFAULT

APP = "davinci-util"

# subsai ships as a standalone venv; this is the author's default install path.
# Overridable in Settings for any other machine.
_DEFAULT_SUBSAI = "/home/kags/self/subsai/subsai/bin/subsai"


def config_file() -> Path:
    return user_config_path(APP) / "config.json"


def resolve_path(value: str) -> str | None:
    """Absolute path for a tool: a configured file as-is, else a PATH lookup."""
    if Path(value).is_file():
        return value
    return shutil.which(value)


@dataclass
class Config:
    ffmpeg: str = "ffmpeg"
    ffprobe: str = "ffprobe"
    yt_dlp: str = "yt-dlp"
    subsai: str = _DEFAULT_SUBSAI
    jobs: int = 2
    mp4_preset: str = MP4_PRESET_DEFAULT

    @classmethod
    def load(cls) -> "Config":
        f = config_file()
        try:
            data = json.loads(f.read_text())
        except (OSError, json.JSONDecodeError):
            return cls()
        known = {fld.name for fld in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in known})

    def save(self) -> None:
        f = config_file()
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(asdict(self), indent=2))

    def resolve(self, tool: str) -> str | None:
        """Absolute path for a tool attribute, or None if it can't be found."""
        return resolve_path(getattr(self, tool))
