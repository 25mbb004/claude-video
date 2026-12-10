---
name: video-edit
version: "0.3.0"
description: Edit video files locally with ffmpeg. Use for trimming, cutting out sections (filler, dead air, mistakes), joining clips, crossfades, reframing to 9:16 / 1:1 / 4:5, speed changes, swapping or ducking audio, loudness normalisation, burning in captions, logos and titles, compressing, converting, GIFs and thumbnails. Pairs with /watch, which supplies the timestamps that say where to cut.
argument-hint: "<video-path> <what to do>"
allowed-tools: Bash, Read, AskUserQuestion
homepage: https://github.com/bradautomates/claude-video
repository: https://github.com/bradautomates/claude-video
author: bradautomates
license: MIT
user-invocable: true
---

# /video-edit

You can't scrub a timeline, but you can read one. `/watch` gives you a timestamped transcript and frames. This skill turns decisions made from that evidence into rendered files using `ffmpeg`. One bundled script, `cut.py`, handles the most error-prone job (frame-accurate multi-segment cuts). Everything else is a single ffmpeg command from `references/recipes.md`.

## Resolve `SKILL_DIR` (do this before any command)

Set `SKILL_DIR` to the **absolute path of the directory containing THIS SKILL.md you just Read**. The script and reference are siblings of this file in every install layout (`…/skills/video-edit/scripts/cut.py`, `~/.codex/skills/video-edit/scripts/cut.py`, `~/.agents/skills/video-edit/scripts/cut.py`). Do not rely on harness-specific variables.

```bash
SKILL_DIR="<absolute path of the directory containing the SKILL.md you Read>"
[ -f "$SKILL_DIR/scripts/cut.py" ] || { echo "ERROR: cut.py not under SKILL_DIR=$SKILL_DIR" >&2; exit 1; }
command -v ffmpeg >/dev/null && command -v ffprobe >/dev/null || echo "MISSING: ffmpeg/ffprobe"
```

If ffmpeg is missing: on macOS run `brew install ffmpeg`. Elsewhere, tell the user the install command (`sudo apt install -y ffmpeg`, `winget install Gyan.FFmpeg`) and stop. If `/watch` is installed, its `setup.py` installs ffmpeg automatically on macOS. On Windows, use `python` instead of `python3`.

## Ground rules

1. **Never overwrite the source.** Write to a new file (`<name>.edit.mp4`, `<name>.vertical.mp4`, …) next to the input unless the user names an output. `cut.py` refuses to write over its input; hold yourself to the same rule with raw ffmpeg.
2. **Probe first.** Run `ffprobe` (recipes §1) before any edit so you know duration, resolution, fps, and whether there's an audio stream. Many commands differ when audio is absent.
3. **Plan before rendering anything destructive or long.** For cuts, show the user the keep/remove list with timestamps and the resulting duration (`cut.py --dry-run` prints this). Get a yes before rendering if the edit removes content they haven't explicitly listed. Mechanical requests ("make it vertical", "compress to under 25 MB") don't need a confirmation round.
4. **Verify the output.** After rendering, `ffprobe` the result and check duration/resolution against the plan. For visual changes (reframe, captions, overlay), grab a frame (recipes §11 thumbnail) and Read it before telling the user it's done.
5. **Re-encode only when needed.** `-c copy` is lossless and instant but snaps to keyframes. Anything that changes pixels or needs exact cut points re-encodes (H.264, CRF 20 default).

## Step 1: figure out what to cut (when the edit depends on content)

If the request depends on what's in the video ("remove the ums", "cut the boring intro", "keep only the part about pricing", "make a 30-second highlight"), you need evidence first:

- **If `/watch` is installed**, run it on the file. `--detail transcript` is enough for speech-driven edits. Use the default detail when visuals matter (find the moment the demo starts, where the slide changes). You get a timestamped transcript plus frames.
- **Without `/watch`**: use `silencedetect` and scene detection (recipes §12) for mechanical cut points, and ask the user for timestamps for anything semantic.

Then choose cuts using these editorial rules:

| Cut | Keep |
|---|---|
| False starts and repeated takes (keep the last clean one) | Natural breath pauses of ~0.3 to 0.8 s between sentences |
| Dead air over ~1 s (shrink to ~0.4 s, don't remove entirely) | Deliberate pauses for emphasis or a punchline |
| Filler ("um", "uh") only when it sits at a phrase boundary | Verbal bridges ("so", "now", "anyway") that carry the flow |
| Off-topic tangents, setup chatter, "can you hear me?" | Reactions and laughter that make the moment |

Caption timestamps are approximate (±0.3 s typical, worse for auto-captions). Pad each cut inward by ~0.1 to 0.15 s so you don't clip the first or last syllable. Run `silencedetect` around a cut point to snap it to the actual gap. Filler words buried mid-sentence usually can't be removed cleanly at caption precision, so leave them in and say so.

## Step 2: cut with `cut.py`

```bash
# Keep only these ranges, in order
python3 "${SKILL_DIR}/scripts/cut.py" in.mp4 in.edit.mp4 --keep 0:04.2-1:12,1:30-2:45.5

# Remove these ranges, keep everything else (open end = to the end of the file)
python3 "${SKILL_DIR}/scripts/cut.py" in.mp4 in.edit.mp4 --remove 0:00-0:03.8,4:10-4:31,9:55-

# Preview the plan + exact ffmpeg command without rendering
python3 "${SKILL_DIR}/scripts/cut.py" in.mp4 in.edit.mp4 --remove 4:10-4:31 --dry-run
```

- Times: `SS`, `MM:SS`, `HH:MM:SS`, decimals allowed. Overlapping ranges are merged. Ranges are clamped to the file's length.
- One re-encode pass (trim + concat), so every cut is frame-accurate, and A/V stay in sync. An 8 ms audio fade at each join removes clicks (`--no-declick` turns it off).
- Works on video-only and audio-only inputs.
- `--crf` (default 20; lower means higher quality) and `--preset` (default `medium`; `veryfast` for quick drafts).
- Prints JSON: kept `segments`, `expected_duration`, `removed_seconds`, and `output_duration` after render. Report the before → after duration to the user.

For a single quick trim where keyframe accuracy is fine, recipes §2 (stream copy) is instant.

## Step 3: everything else, via `references/recipes.md`

Read `${SKILL_DIR}/references/recipes.md` and use the matching section:

| Need | Section |
|---|---|
| Inspect a file | §1 |
| Fast lossless trim | §2 |
| Join clips (same or mixed sources) | §3 |
| Crossfade / transitions | §4 |
| Vertical / square / 4:5 (bars, crop, or blurred fill) | §5 |
| Speed up / slow down | §6 |
| Extract, replace, mute, duck music under speech, normalise loudness | §7 |
| Burn in or attach captions (incl. building an SRT from a /watch transcript) | §8 |
| Logo, title text, fade in/out | §9 |
| Compress, size cap, downscale, WebM | §10 |
| GIF, thumbnail, still + audio → video | §11 |
| Auto-find silences and scene cuts | §12 |

Chain operations in a sensible order: **cut → reframe → overlays/captions → audio mix/loudness → final compress**. Each stage reads the previous stage's output. Use intermediate files in a temp dir, and delete them once the final file is verified. Captions must be timed against the *cut* timeline: build the SRT after cutting (re-run `/watch --detail transcript` on the cut file), or shift times by the removed durations.

## Common workflows

- **Clean up a talking-head recording**: `/watch --detail transcript` → list false starts, dead air, and off-topic bits with timestamps → show the plan → `cut.py --remove …` → loudness normalise (§7) → report the new length.
- **Long video to vertical short**: `/watch` to find the strongest 20 to 60 s → `cut.py --keep` → reframe (§5, crop for faces, blurred fill for screen content) → burn captions (§8) → compress (§10).
- **Highlight reel**: pick 3 to 8 moments from the transcript and frames → `cut.py --keep` (ranges play in timeline order; to reorder, cut each range to its own file and join with §3) → optional music bed with ducking (§7).
- **Platform delivery**: probe → reframe → `loudnorm` to -14 LUFS → H.264 with `+faststart` (§10).

## Limits

- No timeline UI, no keyframed motion graphics, no colour grading by eye, no AI generation. For animated titles or motion design use a dedicated tool (Remotion, After Effects); this skill covers cuts, assembly, formatting, and delivery.
- Cut precision is bounded by the timestamps you have: frame-exact if you give exact times, ±0.3 s if they come from captions.
- Re-encoding costs time, and speed depends heavily on the machine and resolution. Use `--preset veryfast` for drafts and warn the user before starting a render on more than ~10 minutes of footage.

## Security & Permissions

- Runs `ffmpeg` / `ffprobe` locally on files the user points at. No network access, no uploads, no API keys.
- Writes only the output files you name, plus a temporary filter-graph file for very long cut lists (deleted after the run).
- Bundled script: `scripts/cut.py` (pure Python stdlib). Review it before first use.
