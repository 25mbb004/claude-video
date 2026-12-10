"""video-edit skill: cut.py range parsing, planning, and real ffmpeg renders."""
from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

CUT_PATH = (
    Path(__file__).resolve().parent.parent
    / "skills" / "video-edit" / "scripts" / "cut.py"
)
_spec = importlib.util.spec_from_file_location("video_edit_cut", CUT_PATH)
cut = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cut)


# ---------- pure helpers ----------

def test_parse_time_formats():
    assert cut.parse_time("90") == 90.0
    assert cut.parse_time("1:05") == 65.0
    assert cut.parse_time("1:00:02.5") == 3602.5


@pytest.mark.parametrize("bad", ["", "a:b", "1:2:3:4", "-5"])
def test_parse_time_rejects(bad):
    with pytest.raises(ValueError):
        cut.parse_time(bad)


def test_parse_ranges_open_end_and_spaces():
    assert cut.parse_ranges(" 0:05-0:30 , 1:10- ") == [(5.0, 30.0), (70.0, None)]


@pytest.mark.parametrize("bad", ["", "5", "10-5", "3-3"])
def test_parse_ranges_rejects(bad):
    with pytest.raises(ValueError):
        cut.parse_ranges(bad)


def test_normalize_merges_clamps_and_sorts():
    got = cut.normalize([(8, 20), (0, 2), (1, 3), (5, None)], duration=10)
    assert got == [(0, 3), (5, 10)]


def test_complement():
    assert cut.complement([(0, 1), (4, 6)], 10) == [(1, 4), (6, 10)]
    assert cut.complement([], 5) == [(0, 5)]
    assert cut.complement([(0, 5)], 5) == []


def test_filter_without_audio_has_no_atrim():
    graph = cut.build_filter([(0, 1), (2, 3)], has_video=True, has_audio=False)
    assert "atrim" not in graph
    assert graph.endswith("concat=n=2:v=1:a=0[v]")


def test_filter_declick_toggle():
    on = cut.build_filter([(0, 1)], has_video=False, has_audio=True)
    off = cut.build_filter([(0, 1)], has_video=False, has_audio=True, declick=False)
    assert "afade" in on and "afade" not in off


# ---------- real renders ----------

def _av_clip(path: Path, duration: float = 6.0) -> None:
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-t", str(duration), "-i", "testsrc=s=160x120:r=25",
            "-f", "lavfi", "-t", str(duration), "-i", "sine=f=440:r=48000",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
            str(path),
        ],
        check=True, capture_output=True,
    )


@pytest.fixture(scope="module")
def av_clip(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("edit") / "av.mp4"
    _av_clip(path)
    return path


def _run(capsys, *argv: str) -> tuple[int, dict | None]:
    code = cut.main(list(argv))
    out = capsys.readouterr().out
    return code, (json.loads(out) if out.strip() else None)


def test_keep_render_duration(av_clip, tmp_path, capsys):
    out = tmp_path / "keep.mp4"
    code, plan = _run(capsys, str(av_clip), str(out), "--keep", "0:01-0:02,3-4.5")
    assert code == 0
    assert plan["segments"] == [[1.0, 2.0], [3.0, 4.5]]
    assert plan["has_audio"] and plan["has_video"]
    assert abs(plan["output_duration"] - 2.5) < 0.15


def test_remove_render_duration(av_clip, tmp_path, capsys):
    out = tmp_path / "remove.mp4"
    code, plan = _run(capsys, str(av_clip), str(out), "--remove", "0-1,5-")
    assert code == 0
    assert plan["segments"] == [[1.0, 5.0]]
    assert abs(plan["output_duration"] - 4.0) < 0.15


def test_video_only_input(cut_clip, tmp_path, capsys):
    out = tmp_path / "silent.mp4"
    code, plan = _run(capsys, str(cut_clip), str(out), "--keep", "0.4-1.6")
    assert code == 0
    assert plan["has_audio"] is False
    assert abs(plan["output_duration"] - 1.2) < 0.15


def test_long_graph_uses_script_file(av_clip, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(cut, "INLINE_FILTER_LIMIT", 10)
    out = tmp_path / "script.mp4"
    code, plan = _run(capsys, str(av_clip), str(out), "--keep", "0-1,2-3")
    assert code == 0
    assert abs(plan["output_duration"] - 2.0) < 0.15


def test_dry_run_renders_nothing(av_clip, tmp_path, capsys):
    out = tmp_path / "dry.mp4"
    code, plan = _run(capsys, str(av_clip), str(out), "--remove", "2-3", "--dry-run")
    assert code == 0
    assert not out.exists()
    assert plan["command"][0] == "ffmpeg"
    assert plan["expected_duration"] == 5.0


def test_remove_everything_errors(av_clip, tmp_path, capsys):
    code, _ = _run(capsys, str(av_clip), str(tmp_path / "x.mp4"), "--remove", "0-")
    assert code == 2


def test_refuses_overwriting_input(av_clip, capsys):
    code, _ = _run(capsys, str(av_clip), str(av_clip), "--keep", "0-1")
    assert code == 2
