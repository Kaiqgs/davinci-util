"""health command — dependency checks (mirrors cli.py `health`).

Pure and synchronous: resolves each external tool via Config and reports whether
the GUI's live-sync dependency (watchdog) imports. The Health panel renders these.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, version

from ..config import Config, resolve_path
from .ytdl import base_command


@dataclass(frozen=True)
class Dep:
    name: str
    ok: bool
    detail: str


def check(cfg: Config) -> list[Dep]:
    out: list[Dep] = []
    for name, val, desc in (
        ("ffmpeg", cfg.ffmpeg, "video encoding (proxy, mp4)"),
        ("ffprobe", cfg.ffprobe, "duration detection (proxy, mp4)"),
        ("subsai", cfg.subsai, "whisper subtitles (srt)"),
    ):
        found = resolve_path(val)
        out.append(Dep(name, bool(found), found or f"MISSING — {desc}"))

    out.append(_ytdl_dep(cfg))

    try:
        import watchdog  # noqa: F401
        out.append(Dep("watchdog", True, "filesystem live-sync"))
    except ImportError:
        out.append(Dep("watchdog", False, "MISSING — uv sync"))
    return out


def _ytdl_dep(cfg: Config) -> Dep:
    # report exactly what commands.ytdl will run
    cmd = base_command(cfg)
    if cmd is None:
        return Dep("yt-dlp", False, "MISSING — youtube download")
    if cmd[0] == sys.executable:
        try:
            detail = f"bundled {version('yt-dlp')}"
        except PackageNotFoundError:
            detail = "bundled module"
        return Dep("yt-dlp", True, detail)
    return Dep("yt-dlp", True, cmd[0])
