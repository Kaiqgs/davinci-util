"""proxy command — DNxHR .mov for DaVinci Resolve (mirrors cli.py `proxy`)."""
from __future__ import annotations

from pathlib import Path

from ..codecs import PROXY_ARGS
from ..config import Config
from . import Job, ffmpeg_job


def job_for(src: Path, dst: Path, cfg: Config) -> Job:
    return ffmpeg_job(src, dst, PROXY_ARGS, cfg)
