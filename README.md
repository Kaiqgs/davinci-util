# davinci-util

A PySide6 GUI for the video pipeline in [`cli.py`](cli.py): build DaVinci Resolve
proxies, generate whisper subtitles, export YouTube-ready mp4s and pull YouTube
audio — all relative to a chosen **project folder**.

The original `cli.py` is left untouched; `src/davinci_util/` is a clean re-implementation
of the same pipeline behind a graphical front end.

> **Why DNxHR proxies?** DaVinci Resolve on Linux (Ubuntu) ships without licensed
> H.264/H.265 decoders, so it won't import most camera or phone footage directly.
> The standard workaround is to transcode each clip to DNxHR in a `.mov` wrapper,
> which Resolve reads natively — that's exactly what the proxy step produces. On
> Ubuntu it's effectively mandatory, not optional.

## What it does

- **Pick a project folder** — that folder *is* the project. Everything happens
  relative to it. On open it creates `in_video/` and `out_video/` if missing.
- **Proxy section** — lists every clip in `in_video/` with live status:
  `missing` · `synced` · `stale` (source changed after the proxy) · `proxying` · `error`.
  Re-proxy a single file, or *Proxy missing + stale* / *Force re-proxy all*.
  A configurable number of encodes run in parallel.
- **Live sync** — a `watchdog` watcher refreshes status when clips or proxies
  appear, change or disappear outside the app.
- **Generate SRT…** — pick video(s), pick where each `.srt` is saved (whisper via subsai).
- **Export MP4…** — pick video(s) and an output path/folder (h264, 10-bit, YT-tuned).
- **YouTube Download…** — paste a URL, tick *Audio only (.wav)*, choose where it saves.
- **Health dock** — shows which external tools (ffmpeg, ffprobe, yt-dlp, subsai)
  and Python deps are present.

## Architecture

One-directional dependencies — nothing below the GUI line imports Qt:

```
media · codecs · config · project     pure core (file logic, codec args, scanning)
        ▲
commands/  proxy · mp4 · srt · ytdl · health    build Job specs (what to run)
        ▲
gui/  runner(QProcess) · watcher(watchdog) · proxy_panel · dialogs · main_window
```

- **Commands** build a `Job` (argv + metadata); they never execute anything.
- **`gui/runner.py`** is the only executor: a `QProcess` pool with a concurrency
  cap that parses ffmpeg `-progress` and emits Qt signals.
- Codec args live once in `codecs.py`; tool paths live in `config.py` (not hardcoded),
  so the app is portable across machines.

```
src/davinci_util/
├── media.py        VIDEO_EXTS, safe_stem, proxy_name, duration + progress parsing
├── codecs.py       PROXY_ARGS / MP4_ARGS (single source of truth)
├── config.py       persisted tool paths + worker count
├── project.py      Project(root): ensure(), scan() -> proxy status
├── commands/       proxy · mp4 · srt · ytdl · health   (pure Job factories)
└── gui/            runner · watcher · proxy_panel · health_panel · dialogs · main_window · app
```

## Requirements

External tools (not bundled — the Health dock reports what's missing):

| tool   | used by        | install |
|--------|----------------|---------|
| ffmpeg, ffprobe | proxy, mp4 | distro package |
| yt-dlp | YouTube download | bundled — `uv sync` installs it into the venv |
| subsai | SRT subtitles | https://github.com/abdeladim-s/subsai (its own venv) |

yt-dlp ships as a project dependency and runs inside this app's interpreter, so a
broken system `yt-dlp` (e.g. an old Python 3.8 one) is never used. To force a
specific binary instead, set its path in **Settings → yt-dlp**.

subsai's path is configured in **Settings** (default is the author's install path).

## Install (app launcher)

```bash
uv tool install .                                  # davinci-util -> ~/.local/bin
cp packaging/davinci-util.desktop ~/.local/share/applications/
sed -i "s|Exec=davinci-util|Exec=$HOME/.local/bin/davinci-util|" \
    ~/.local/share/applications/davinci-util.desktop
update-desktop-database ~/.local/share/applications
```

"DaVinci Util" then shows in your app menu. yt-dlp is pulled into the tool's venv;
ffmpeg + subsai stay system tools (the Health dock flags any missing).

## Run (development)

```bash
uv sync
uv run davinci-util          # or:  uv run python -m davinci_util
```

## Test

```bash
uv run pytest           # covers the pure core (no Qt, no encoding)
```

## Build a standalone app

```bash
uv run pyinstaller davinci_util.spec --noconfirm
./dist/DaVinciUtil/DaVinciUtil
```

This bundles the Python GUI and Qt. ffmpeg / yt-dlp / subsai stay as system tools
(subsai alone ships multi-GB whisper weights) — the Health dock flags any absent.

## Notes

- mp4 is 10-bit, tuned for YouTube ingest. For universal local playback swap to
  8-bit in `codecs.py` (`high` / `yuv420p`).
- **mp4 speed**: `-threads 0` already uses every core, so one export saturates the
  CPU — more parallel workers only help *batches* of files, not a single encode.
  The quality-neutral speed knob is the x264 **preset** (Settings → *mp4 preset*):
  CRF 16 fixes quality; a faster preset just produces larger files, faster. Default
  is `slow` (smallest files).
- subsai writes `<source>.srt` beside the input; the app moves it to your chosen
  path afterwards.
