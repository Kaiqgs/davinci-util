"""Command layer: pure factories that build `Job` specs.

A command knows *what* to run (argv + metadata). It does not know *how* — no Qt,
no threads, no subprocess. Execution lives in `gui.runner`. That split keeps the
same Job objects runnable by any executor and keeps codec/tool knowledge in one
place (orthogonality + DRY).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..config import Config
from ..media import probe_duration_us


@dataclass
class Job:
    argv: list[str]
    label: str
    src: Path | None = None
    dst: Path | None = None
    duration_us: int = 0       # > 0 enables a real % bar (ffmpeg jobs)
    cwd: Path | None = None

    @property
    def has_progress(self) -> bool:
        return self.duration_us > 0


def ffmpeg_job(src: Path, dst: Path, codec_args: list[str], cfg: Config) -> Job:
    """Shared builder for the two ffmpeg encoders (proxy, mp4).

    Both differ only by codec args, so the command line is assembled exactly once.
    `-progress pipe:1` streams machine-readable progress the runner parses.
    """
    ffmpeg = cfg.resolve("ffmpeg") or "ffmpeg"
    argv = [
        ffmpeg, "-y", "-i", str(src), *codec_args,
        "-nostats", "-loglevel", "error", "-progress", "pipe:1", str(dst),
    ]
    dur = probe_duration_us(src, cfg.resolve("ffprobe") or "ffprobe")
    return Job(argv=argv, label=src.name, src=src, dst=dst, duration_us=dur)
