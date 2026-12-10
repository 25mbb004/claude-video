#!/usr/bin/env python3
"""cut.py — frame-accurate multi-segment cut for the video-edit skill.

Keep (or remove) a list of time ranges from one input and render a single
output in one ffmpeg pass. Stream-copy cuts snap to keyframes and drift; this
re-encodes through trim/atrim + concat so every cut lands where it was asked.

    python3 cut.py in.mp4 out.mp4 --keep 0:05-0:30,1:10-2:00
    python3 cut.py in.mp4 out.mp4 --remove 0:00-0:04.5,3:12-3:20
    python3 cut.py in.mp4 out.mp4 --remove 3:12- --dry-run

Ranges are ``START-END`` separated by commas. Times take ``SS``, ``MM:SS`` or
``HH:MM:SS`` with optional decimals. An empty END means "to the end of the
input". Overlapping or touching ranges are merged.

Pure stdlib; needs ``ffmpeg`` and ``ffprobe`` on PATH.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

MIN_SEGMENT = 0.05  # seconds; shorter keep-segments are dropped as noise
DECLICK = 0.008     # seconds of audio fade at each cut boundary
INLINE_FILTER_LIMIT = 6000  # longer graphs go through a filter script file


def parse_time(text: str) -> float:
    """Parse ``SS``, ``MM:SS`` or ``HH:MM:SS`` (decimals allowed) to seconds."""
    raw = text.strip()
    if not raw:
        raise ValueError("empty time")
    parts = raw.split(":")
    if len(parts) > 3:
        raise ValueError(f"bad time {text!r}")
    try:
        nums = [float(p) for p in parts]
    except ValueError:
        raise ValueError(f"bad time {text!r}") from None
    if any(n < 0 for n in nums):
        raise ValueError(f"negative time {text!r}")
    seconds = 0.0
    for n in nums:
        seconds = seconds * 60 + n
    return seconds


def parse_ranges(spec: str) -> list[tuple[float, float | None]]:
    """Parse ``"0:05-0:30,1:10-"`` into ``[(5.0, 30.0), (70.0, None)]``."""
    ranges: list[tuple[float, float | None]] = []
    for chunk in spec.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        if "-" not in chunk:
            raise ValueError(f"range {chunk!r} needs START-END")
        start_s, end_s = chunk.split("-", 1)
        start = parse_time(start_s)
        end = parse_time(end_s) if end_s.strip() else None
        if end is not None and end <= start:
            raise ValueError(f"range {chunk!r} ends before it starts")
        ranges.append((start, end))
    if not ranges:
        raise ValueError("no ranges given")
    return ranges


def normalize(
    ranges: list[tuple[float, float | None]], duration: float
) -> list[tuple[float, float]]:
    """Clamp to [0, duration], resolve open ends, sort, and merge overlaps."""
    clamped: list[tuple[float, float]] = []
    for start, end in ranges:
        e = duration if end is None else min(end, duration)
        s = min(start, duration)
        if e > s:
            clamped.append((s, e))
    clamped.sort()
    merged: list[tuple[float, float]] = []
    for s, e in clamped:
        if merged and s <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))
    return merged


def complement(
    removed: list[tuple[float, float]], duration: float
) -> list[tuple[float, float]]:
    """Return the parts of [0, duration] not covered by ``removed`` (merged)."""
    keep: list[tuple[float, float]] = []
    cursor = 0.0
    for s, e in removed:
        if s > cursor:
            keep.append((cursor, s))
        cursor = max(cursor, e)
    if cursor < duration:
        keep.append((cursor, duration))
    return keep


def probe(path: str) -> tuple[float, bool, bool]:
    """Return (duration_seconds, has_video, has_audio) via ffprobe."""
    result = subprocess.run(
        [
            "ffprobe", "-v", "error", "-print_format", "json",
            "-show_entries", "format=duration:stream=codec_type",
            path,
        ],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"ffprobe failed on {path}: {result.stderr.strip()}")
    data = json.loads(result.stdout or "{}")
    kinds = {s.get("codec_type") for s in data.get("streams", [])}
    try:
        duration = float(data.get("format", {}).get("duration"))
    except (TypeError, ValueError):
        raise RuntimeError(f"could not read duration of {path}") from None
    return duration, "video" in kinds, "audio" in kinds


def build_filter(
    segments: list[tuple[float, float]], has_video: bool, has_audio: bool,
    declick: bool = True,
) -> str:
    """Build a trim/atrim + concat filter graph labelled [v]/[a]."""
    parts: list[str] = []
    labels: list[str] = []
    for i, (s, e) in enumerate(segments):
        if has_video:
            parts.append(
                f"[0:v]trim=start={s:.3f}:end={e:.3f},setpts=PTS-STARTPTS[v{i}]"
            )
            labels.append(f"[v{i}]")
        if has_audio:
            chain = f"[0:a]atrim=start={s:.3f}:end={e:.3f},asetpts=PTS-STARTPTS"
            length = e - s
            if declick and length > 4 * DECLICK:
                chain += (
                    f",afade=t=in:st=0:d={DECLICK}"
                    f",afade=t=out:st={length - DECLICK:.3f}:d={DECLICK}"
                )
            parts.append(chain + f"[a{i}]")
            labels.append(f"[a{i}]")
    outs = ("[v]" if has_video else "") + ("[a]" if has_audio else "")
    parts.append(
        "".join(labels)
        + f"concat=n={len(segments)}:v={int(has_video)}:a={int(has_audio)}{outs}"
    )
    return ";".join(parts)


def build_command(
    src: str, dst: str, graph_args: list[str], has_video: bool, has_audio: bool,
    crf: int, preset: str,
) -> list[str]:
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", src, *graph_args]
    if has_video:
        cmd += ["-map", "[v]", "-c:v", "libx264", "-crf", str(crf),
                "-preset", preset, "-pix_fmt", "yuv420p"]
    if has_audio:
        cmd += ["-map", "[a]", "-c:a", "aac", "-b:a", "192k"]
    if dst.lower().endswith((".mp4", ".mov", ".m4v")):
        cmd += ["-movflags", "+faststart"]
    cmd.append(dst)
    return cmd


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("input")
    ap.add_argument("output")
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--keep", help="ranges to keep, e.g. 0:05-0:30,1:10-2:00")
    mode.add_argument("--remove", help="ranges to cut out, e.g. 0:00-0:04,3:12-")
    ap.add_argument("--crf", type=int, default=20, help="x264 quality (default 20)")
    ap.add_argument("--preset", default="medium", help="x264 preset (default medium)")
    ap.add_argument("--no-declick", action="store_true",
                    help="skip the 8 ms audio fade at each cut")
    ap.add_argument("--dry-run", action="store_true",
                    help="print the plan and ffmpeg command without rendering")
    args = ap.parse_args(argv)

    for binary in ("ffmpeg", "ffprobe"):
        if shutil.which(binary) is None:
            print(f"error: {binary} not found on PATH", file=sys.stderr)
            return 2
    if not os.path.isfile(args.input):
        print(f"error: input not found: {args.input}", file=sys.stderr)
        return 2
    if os.path.abspath(args.input) == os.path.abspath(args.output):
        print("error: output must differ from input", file=sys.stderr)
        return 2

    try:
        duration, has_video, has_audio = probe(args.input)
        ranges = parse_ranges(args.keep or args.remove)
    except (RuntimeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not (has_video or has_audio):
        print("error: input has no audio or video stream", file=sys.stderr)
        return 2

    merged = normalize(ranges, duration)
    segments = merged if args.keep else complement(merged, duration)
    segments = [(s, e) for s, e in segments if e - s >= MIN_SEGMENT]
    if not segments:
        print("error: nothing left to keep after applying the ranges", file=sys.stderr)
        return 2

    graph = build_filter(segments, has_video, has_audio, declick=not args.no_declick)
    script_path = None
    if len(graph) > INLINE_FILTER_LIMIT:
        fd, script_path = tempfile.mkstemp(suffix=".ffgraph")
        with os.fdopen(fd, "w") as fh:
            fh.write(graph)
        graph_args = ["-filter_complex_script", script_path]
    else:
        graph_args = ["-filter_complex", graph]
    cmd = build_command(args.input, args.output, graph_args, has_video, has_audio,
                        args.crf, args.preset)

    kept = sum(e - s for s, e in segments)
    plan = {
        "input": args.input,
        "output": args.output,
        "input_duration": round(duration, 3),
        "segments": [[round(s, 3), round(e, 3)] for s, e in segments],
        "expected_duration": round(kept, 3),
        "removed_seconds": round(duration - kept, 3),
        "has_video": has_video,
        "has_audio": has_audio,
    }
    try:
        if args.dry_run:
            plan["command"] = cmd
            print(json.dumps(plan, indent=2))
            return 0
        result = subprocess.run(cmd, capture_output=True, text=True)
        if (result.returncode != 0 and script_path
                and "filter_complex_script" in result.stderr):
            # ffmpeg 7+ spells the file form "-/filter_complex"; older builds
            # only know -filter_complex_script. Retry with the new spelling.
            cmd[cmd.index("-filter_complex_script")] = "-/filter_complex"
            result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            print(f"error: ffmpeg failed:\n{result.stderr.strip()}", file=sys.stderr)
            return 1
        plan["output_duration"] = round(probe(args.output)[0], 3)
        print(json.dumps(plan, indent=2))
        return 0
    finally:
        if script_path:
            os.unlink(script_path)


if __name__ == "__main__":
    sys.exit(main())
