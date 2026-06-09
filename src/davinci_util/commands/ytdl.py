"""youtube command — yt-dlp audio (wav) or video (mirrors/extends cli.py `yt-wav`).

audio_only=True reproduces cli.py exactly: `--extract-audio --audio-format wav`.
audio_only=False grabs best video+audio merged to mp4. `out_template` is a yt-dlp
output template like `/path/name.%(ext)s`, so the caller controls the save location.

Invocation precedence (see `base_command`): an explicitly configured binary wins;
otherwise yt-dlp runs as a module inside our own interpreter. That avoids a broken
system install (e.g. a stale Python 3.8 yt-dlp missing _cffi_backend) and keeps the
app self-contained.
"""
from __future__ import annotations

import re
import sys
from importlib.util import find_spec

from ..config import Config, resolve_path
from . import Job

_URL_RE = re.compile(r"https?://\S+")


def extract_url(text: str) -> str | None:
    """First http(s) URL in arbitrary pasted text, or None.

    Guards against non-URL input (e.g. a pasted path) reaching yt-dlp.
    """
    match = _URL_RE.search(text or "")
    return match.group(0) if match else None


def base_command(cfg: Config) -> list[str] | None:
    """The argv prefix that launches yt-dlp, or None if it can't be found."""
    if cfg.yt_dlp != "yt-dlp":  # explicit user override
        binary = resolve_path(cfg.yt_dlp)
        if binary:
            return [binary]
    if not getattr(sys, "frozen", False) and find_spec("yt_dlp") is not None:
        return [sys.executable, "-m", "yt_dlp"]
    binary = resolve_path(cfg.yt_dlp)
    return [binary] if binary else None


def job_for(url: str, audio_only: bool, out_template: str, cfg: Config) -> Job:
    argv = list(base_command(cfg) or ["yt-dlp"])

    ffmpeg = cfg.resolve("ffmpeg")  # yt-dlp needs ffmpeg for wav extract / mp4 merge
    if ffmpeg:
        argv += ["--ffmpeg-location", ffmpeg]

    if audio_only:
        argv += ["--extract-audio", "--audio-format", "wav", "-o", out_template, url]
    else:
        argv += ["-f", "bv*+ba/b", "--merge-output-format", "mp4", "-o", out_template, url]
    return Job(argv=argv, label=url)
