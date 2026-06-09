"""Command-layer + config tests. Hermetic: ffprobe is stubbed, nothing spawns."""
import pytest

from pathlib import Path

from davinci_util import commands
from davinci_util.commands import mp4, proxy, srt, ytdl
from davinci_util.config import Config


@pytest.fixture(autouse=True)
def _no_ffprobe(monkeypatch):
    # never spawn ffprobe — keeps the suite fast and machine-independent
    monkeypatch.setattr(commands, "probe_duration_us", lambda *a, **k: 5_000_000)


def test_proxy_job_is_dnxhr_with_progress():
    job = proxy.job_for(Path("in/a.mp4"), Path("out/a.mov"), Config())
    assert "dnxhd" in job.argv
    assert "-progress" in job.argv and "pipe:1" in job.argv
    assert job.argv[-1] == "out/a.mov"
    assert job.has_progress


def test_mp4_job_is_libx264():
    job = mp4.job_for(Path("a.mov"), Path("a.mp4"), Config())
    assert "libx264" in job.argv
    assert job.argv[-1] == "a.mp4"


def test_mp4_preset_comes_from_config():
    job = mp4.job_for(Path("a.mov"), Path("a.mp4"), Config(mp4_preset="medium"))
    assert job.argv[job.argv.index("-preset") + 1] == "medium"
    assert "-crf" in job.argv and "16" in job.argv  # quality unchanged


def test_srt_job_targets_sibling_srt():
    job = srt.job_for(Path("clip.mp4"), Config())
    assert job.dst == Path("clip.srt")
    assert not job.has_progress


def test_ytdl_audio_only_extracts_wav():
    job = ytdl.job_for("URL", True, "out.%(ext)s", Config())
    assert "--extract-audio" in job.argv and "wav" in job.argv


def test_ytdl_video_merges_mp4():
    job = ytdl.job_for("URL", False, "out.%(ext)s", Config())
    assert "--merge-output-format" in job.argv and "mp4" in job.argv
    assert "--extract-audio" not in job.argv


def test_ytdl_runs_bundled_module_by_default():
    # default config has no explicit binary -> use yt-dlp in our interpreter,
    # not a (possibly broken) system install
    import sys
    job = ytdl.job_for("URL", True, "out.%(ext)s", Config())
    assert job.argv[:3] == [sys.executable, "-m", "yt_dlp"]


def test_extract_url_pulls_link_from_noise():
    from davinci_util.commands.ytdl import extract_url
    assert extract_url("project: /x\nhttps://youtu.be/abc?z=1") == "https://youtu.be/abc?z=1"
    assert extract_url("https://www.youtube.com/watch?v=ID extra") == "https://www.youtube.com/watch?v=ID"
    assert extract_url("not a url") is None
    assert extract_url("") is None


def test_ytdl_honours_explicit_binary(tmp_path):
    fake = tmp_path / "yt-dlp"
    fake.write_text("#!/bin/sh\n")
    fake.chmod(0o755)
    job = ytdl.job_for("URL", False, "out.%(ext)s", Config(yt_dlp=str(fake)))
    assert job.argv[0] == str(fake)


def test_config_round_trip(tmp_path, monkeypatch):
    import davinci_util.config as config_mod
    monkeypatch.setattr(config_mod, "config_file", lambda: tmp_path / "config.json")
    Config(jobs=7, subsai="/x/subsai").save()
    loaded = Config.load()
    assert loaded.jobs == 7
    assert loaded.subsai == "/x/subsai"


def test_config_resolve_falls_back_to_path(monkeypatch):
    monkeypatch.setattr("shutil.which", lambda name: "/usr/bin/ffmpeg")
    assert Config(ffmpeg="ffmpeg").resolve("ffmpeg") == "/usr/bin/ffmpeg"
