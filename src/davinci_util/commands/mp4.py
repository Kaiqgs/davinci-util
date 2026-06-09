"""mp4 command — YouTube-ready h264 (mirrors cli.py `mp4`)."""
from __future__ import annotations

from pathlib import Path

from ..codecs import mp4_args
from ..config import Config
from . import Job, ffmpeg_job


def job_for(src: Path, dst: Path, cfg: Config) -> Job:
    return ffmpeg_job(src, dst, mp4_args(cfg.mp4_preset), cfg)
