"""Tests for the pure layer — no Qt, no real encoding. Fast and deterministic."""
from pathlib import Path

from davinci_util.media import is_video_file, proxy_name, safe_stem
from davinci_util.project import Project, ProxyState


def test_safe_stem_sanitises():
    assert safe_stem("my clip's \"take\"") == "my_clips_take"


def test_is_video_file_by_extension():
    assert is_video_file(Path("a.MOV"))
    assert is_video_file(Path("a.mkv"))
    assert not is_video_file(Path("a.txt"))


def test_proxy_name_is_mov_with_safe_stem():
    assert proxy_name(Path("in/My Clip.mp4")) == "My_Clip.mov"


def test_ensure_creates_dirs(tmp_path):
    proj = Project(tmp_path)
    proj.ensure()
    assert proj.in_dir.is_dir()
    assert proj.out_dir.is_dir()


def test_scan_reports_states(tmp_path):
    proj = Project(tmp_path)
    proj.ensure()
    src = proj.in_dir / "clip.mp4"
    src.write_bytes(b"x")

    (missing,) = proj.scan()
    assert missing.state is ProxyState.MISSING

    dst = proj.out_dir / "clip.mov"
    dst.write_bytes(b"y")
    import os
    os.utime(dst, (src.stat().st_atime + 10, src.stat().st_mtime + 10))
    (synced,) = proj.scan()
    assert synced.state is ProxyState.SYNCED

    os.utime(src, (dst.stat().st_atime + 100, dst.stat().st_mtime + 100))
    (stale,) = proj.scan()
    assert stale.state is ProxyState.STALE


def test_scan_skips_non_video(tmp_path):
    proj = Project(tmp_path)
    proj.ensure()
    (proj.in_dir / "notes.txt").write_text("hi")
    assert proj.scan() == []
