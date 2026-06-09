"""Pure media helpers shared by every command.

No Qt, no CLI. The single source of truth for "what is a video", how proxy files
are named, duration probing and ffmpeg progress parsing. Everything above this
layer reuses these — DRY heart of the package.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

VIDEO_EXTS = {
    ".mp4", ".mkv", ".avi", ".mov", ".webm", ".flv", ".wmv",
    ".ts", ".mts", ".m2ts", ".mxf", ".mpg", ".mpeg", ".m4v",
    ".3gp", ".vob", ".ogv", ".rm", ".rmvb", ".asf", ".divx",
    ".f4v", ".m2v", ".dv", ".gif",
}


def is_video_file(path: Path) -> bool:
    return path.suffix.lower() in VIDEO_EXTS


def safe_stem(name: str) -> str:
    """Sanitise a stem for use as an output filename (matches cli.py)."""
    return name.replace(" ", "_").replace("'", "").replace('"', "")


def proxy_name(src: Path) -> str:
    """Output filename for a proxy of `src`: safe stem + .mov."""
    return safe_stem(src.stem) + ".mov"


def probe_duration_us(path: Path, ffprobe: str = "ffprobe") -> int:
    """Duration in microseconds via ffprobe, or 0 if it can't be read."""
    try:
        r = subprocess.run(
            [ffprobe, "-v", "quiet", "-show_entries", "format=duration",
             "-of", "csv=p=0", str(path)],
            capture_output=True, text=True,
        )
        return int(float(r.stdout.strip()) * 1_000_000)
    except (ValueError, OSError):
        return 0


def parse_progress_us(line: str) -> int | None:
    """Pull the microsecond timestamp out of an ffmpeg `-progress` line.

    ffmpeg emits `out_time_us=<n>`; returns n, or None for any other line.
    """
    if line.startswith("out_time_us="):
        try:
            return int(line.split("=", 1)[1])
        except ValueError:
            return None
    return None
