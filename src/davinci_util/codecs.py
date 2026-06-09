"""ffmpeg codec argument sets — single source of truth (mirrors cli.py).

Kept apart from media helpers so the encoding knowledge lives in exactly one place;
proxy and mp4 commands both import from here rather than redefining args.
"""

# DNxHR HQ in a .mov wrapper — DaVinci Resolve's preferred edit proxy.
PROXY_ARGS = [
    "-c:v", "dnxhd", "-profile:v", "dnxhr_hq",
    "-pix_fmt", "yuv422p", "-c:a", "pcm_s16le", "-f", "mov",
]

# x264 presets, slowest -> fastest. CRF holds perceptual quality constant across
# them; a faster preset trades file size for encode speed, not quality.
MP4_PRESETS = [
    "veryslow", "slower", "slow", "medium",
    "fast", "faster", "veryfast", "superfast", "ultrafast",
]
MP4_PRESET_DEFAULT = "slow"


def mp4_args(preset: str = MP4_PRESET_DEFAULT) -> list[str]:
    """YouTube-ready h264 args. Only the preset varies (speed vs size); quality
    is fixed by CRF 16. `-threads 0` already uses every core, so encode speed is
    governed by the preset — not by running more jobs in parallel.

    Tuned for YouTube ingest: 10-bit reduces banding in YT's VP9/AV1 re-encode.
    For universal local playback instead, swap to: high / yuv420p (8-bit).
    """
    return [
        "-c:v", "libx264", "-preset", preset, "-crf", "16",
        "-profile:v", "high10", "-pix_fmt", "yuv420p10le",
        "-threads", "0",
        "-c:a", "aac", "-b:a", "384k",
        "-movflags", "+faststart",
    ]
