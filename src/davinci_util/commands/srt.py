"""srt command — whisper subtitles via subsai (mirrors cli.py `srt`).

subsai writes `<source>.srt` next to the input; there is no ffmpeg-style progress,
so the runner streams its stdout to the log pane instead of a % bar.
"""
from __future__ import annotations

from pathlib import Path

from ..config import Config
from . import Job

MODEL = "linto-ai/whisper-timestamped"
MODEL_CONF = '{"model_type": "large-v3", "segment_type": "word"}'


def job_for(src: Path, cfg: Config) -> Job:
    subsai = cfg.resolve("subsai") or "subsai"
    argv = [subsai, str(src), "-m", MODEL, "-mc", MODEL_CONF]
    return Job(argv=argv, label=src.name, src=src, dst=src.with_suffix(".srt"))
