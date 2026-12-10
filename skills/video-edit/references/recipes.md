# video-edit recipes

ffmpeg commands for the operations `cut.py` doesn't cover. Each one is a single command: swap in your own paths. Run `ffprobe` (recipe 1) first so you know the input's duration, resolution, frame rate, and whether it has audio.

Conventions used below:
- `-y` overwrites the output without prompting. Never point the output at the input.
- `-c copy` = stream copy: instant and lossless, but cuts snap to keyframes. Use it only when that's acceptable.
- Anything that changes pixels (scale, crop, overlay, subtitles, speed) must re-encode: `-c:v libx264 -crf 20 -preset medium -pix_fmt yuv420p`.
- `-movflags +faststart` moves the MP4 index to the front so web players start fast. Add it to any MP4 meant for upload.

---

## 1. Inspect

```bash
ffprobe -v error -show_entries format=duration,size,bit_rate:stream=index,codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels -of json in.mp4
```

## 2. Quick trim (keyframe-accurate, no re-encode)

```bash
ffmpeg -y -ss 00:00:12 -to 00:00:47 -i in.mp4 -c copy -avoid_negative_ts make_zero out.mp4
```

The start may land up to one GOP early (often 2 to 10 s). For a frame-exact single trim, use `cut.py --keep 12-47` instead.

## 3. Join clips

Same codec, resolution, and frame rate (e.g. pieces of one recording):

```bash
printf "file '%s'\n" "$PWD/a.mp4" "$PWD/b.mp4" "$PWD/c.mp4" > list.txt
ffmpeg -y -f concat -safe 0 -i list.txt -c copy joined.mp4
```

Mixed sources: normalise each input, then concat in one filter graph (example: two inputs to 1920x1080 at 30 fps):

```bash
ffmpeg -y -i a.mp4 -i b.mov -filter_complex "[0:v]scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30[v0];[1:v]scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30[v1];[0:a]aresample=48000[a0];[1:a]aresample=48000[a1];[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]" -map "[v]" -map "[a]" -c:v libx264 -crf 20 -pix_fmt yuv420p -c:a aac -b:a 192k joined.mp4
```

Every input needs an audio stream for `a=1`. For a silent input, generate silence: add `-f lavfi -t <dur> -i anullsrc=r=48000:cl=stereo` and use that as its audio.

## 4. Crossfade between two clips

`offset` = (duration of the first clip) − (fade length). Example: 8 s first clip with a 1 s fade, so offset 7:

```bash
ffmpeg -y -i a.mp4 -i b.mp4 -filter_complex "[0:v][1:v]xfade=transition=fade:duration=1:offset=7,format=yuv420p[v];[0:a][1:a]acrossfade=d=1[a]" -map "[v]" -map "[a]" -c:v libx264 -crf 20 -c:a aac out.mp4
```

Both inputs must share resolution, frame rate, and pixel format; normalise first as in recipe 3. Other transitions: `wipeleft`, `slideup`, `circleopen`, `dissolve`, `fadeblack`.

## 5. Reframe for a platform

Fit inside the frame with bars (nothing cropped):

```bash
ffmpeg -y -i in.mp4 -vf "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1" -c:v libx264 -crf 20 -pix_fmt yuv420p -c:a copy vertical.mp4
```

Fill the frame by cropping (centre crop, good for talking heads):

```bash
ffmpeg -y -i in.mp4 -vf "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1" -c:v libx264 -crf 20 -pix_fmt yuv420p -c:a copy vertical.mp4
```

Blurred-background fill (the source sits sharp over a blurred, zoomed copy of itself):

```bash
ffmpeg -y -i in.mp4 -filter_complex "[0:v]split[bg][fg];[bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=20:2[bgb];[fg]scale=1080:1920:force_original_aspect_ratio=decrease[fgs];[bgb][fgs]overlay=(W-w)/2:(H-h)/2,setsar=1[v]" -map "[v]" -map 0:a? -c:v libx264 -crf 20 -pix_fmt yuv420p -c:a copy vertical.mp4
```

| Target | W x H | Aspect |
|---|---|---|
| TikTok / Reels / Shorts | 1080 x 1920 | 9:16 |
| YouTube / X landscape | 1920 x 1080 | 16:9 |
| Instagram feed portrait | 1080 x 1350 | 4:5 |
| Square | 1080 x 1080 | 1:1 |

Off-centre subject: replace `crop=1080:1920` with `crop=1080:1920:X:0`, where X is the left edge in the scaled frame. Read a frame with /watch first to find it.

## 6. Speed change

```bash
# 1.5x: video PTS scaled by 1/1.5, audio tempo 1.5
ffmpeg -y -i in.mp4 -filter_complex "[0:v]setpts=PTS/1.5[v];[0:a]atempo=1.5[a]" -map "[v]" -map "[a]" -c:v libx264 -crf 20 -pix_fmt yuv420p -c:a aac fast.mp4
```

`atempo` accepts 0.5 to 100 per instance. For 0.25x, chain it: `atempo=0.5,atempo=0.5`. For a timelapse with no audio, drop the audio chain and add `-an`.

## 7. Audio

```bash
# Extract (lossless copy if the source is AAC)
ffmpeg -y -i in.mp4 -vn -c:a copy audio.m4a

# Replace the soundtrack, keep the video untouched
ffmpeg -y -i in.mp4 -i music.mp3 -map 0:v -map 1:a -c:v copy -c:a aac -shortest out.mp4

# Mute
ffmpeg -y -i in.mp4 -c:v copy -an muted.mp4

# Music bed under speech: music at 15%, ducked further whenever speech is present
ffmpeg -y -i in.mp4 -i music.mp3 -filter_complex "[1:a]volume=0.15[m];[m][0:a]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[duck];[0:a][duck]amix=inputs=2:duration=first:normalize=0[a]" -map 0:v -map "[a]" -c:v copy -c:a aac out.mp4

# Loudness normalise to -14 LUFS (YouTube / Spotify target), single pass
ffmpeg -y -i in.mp4 -c:v copy -af loudnorm=I=-14:TP=-1.5:LRA=11 -c:a aac -b:a 192k loud.mp4
```

For podcast or voice-only delivery use `I=-16`. The single-pass `loudnorm` is within about 1 LU. For broadcast-exact results run it twice (first with `print_format=json`, then feed `measured_*` values back).

## 8. Captions

Burn in an SRT (styling via libass `force_style`):

```bash
ffmpeg -y -i in.mp4 -vf "subtitles=subs.srt:force_style='FontName=Arial,FontSize=18,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2,Alignment=2,MarginV=40'" -c:v libx264 -crf 20 -pix_fmt yuv420p -c:a copy captioned.mp4
```

Soft subtitles (toggleable, no re-encode):

```bash
ffmpeg -y -i in.mp4 -i subs.srt -map 0 -map 1 -c copy -c:s mov_text -metadata:s:s:0 language=eng soft.mp4
```

Writing the SRT from a /watch transcript: each line is `index`, `HH:MM:SS,mmm --> HH:MM:SS,mmm`, the text, then a blank line. If you cut the video, shift every caption time to the new timeline (subtract the removed time before it) or captions will drift. Escape `:` and `'` in the subtitle path, or `cd` into its folder and pass a bare filename.

## 9. Text, logo, and fades

```bash
# Logo top-right, 40 px margin, scaled to 12% of video width
ffmpeg -y -i in.mp4 -i logo.png -filter_complex "[1:v][0:v]scale2ref=w=iw*0.12:h=ow/mdar[logo][base];[base][logo]overlay=W-w-40:40[v]" -map "[v]" -map 0:a? -c:v libx264 -crf 20 -pix_fmt yuv420p -c:a copy branded.mp4

# Title text for the first 3 seconds (needs an ffmpeg built with libfreetype)
ffmpeg -y -i in.mp4 -vf "drawtext=text='Episode 12':fontcolor=white:fontsize=64:box=1:boxcolor=black@0.5:boxborderw=20:x=(w-text_w)/2:y=h*0.8:enable='lt(t,3)'" -c:v libx264 -crf 20 -pix_fmt yuv420p -c:a copy titled.mp4

# Fade in 0.5 s from black, fade out the last 0.5 s (D = duration from ffprobe)
ffmpeg -y -i in.mp4 -vf "fade=t=in:st=0:d=0.5,fade=t=out:st=D-0.5:d=0.5" -af "afade=t=in:st=0:d=0.5,afade=t=out:st=D-0.5:d=0.5" -c:v libx264 -crf 20 -pix_fmt yuv420p -c:a aac faded.mp4
```

Replace `D-0.5` with the computed number (e.g. `st=59.5`). ffmpeg doesn't evaluate arithmetic there. If `drawtext` errors with "No such filter", that build lacks libfreetype. Burn a one-line SRT with recipe 8 instead.

## 10. Compress and convert

```bash
# General-purpose H.264 (CRF 18 = near-transparent, 23 = default, 28 = small)
ffmpeg -y -i in.mov -c:v libx264 -crf 23 -preset slow -pix_fmt yuv420p -c:a aac -b:a 128k -movflags +faststart out.mp4

# Hit a size cap (e.g. 25 MB for a 60 s clip): video kbps ~= (MB * 8192 / seconds) - audio kbps
ffmpeg -y -i in.mp4 -c:v libx264 -b:v 3200k -maxrate 3200k -bufsize 6400k -preset slow -pix_fmt yuv420p -c:a aac -b:a 128k -movflags +faststart capped.mp4

# Downscale to 720p, keep aspect (-2 keeps the width even)
ffmpeg -y -i in.mp4 -vf "scale=-2:720" -c:v libx264 -crf 23 -pix_fmt yuv420p -c:a copy out720.mp4

# WebM (VP9 + Opus) for the web
ffmpeg -y -i in.mp4 -c:v libvpx-vp9 -crf 32 -b:v 0 -row-mt 1 -c:a libopus -b:a 96k out.webm
```

## 11. GIF and stills

```bash
# Good-looking GIF: 12 fps, 480 px wide, palette generated from the clip itself
ffmpeg -y -ss 5 -t 4 -i in.mp4 -filter_complex "fps=12,scale=480:-1:flags=lanczos,split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4" out.gif

# One frame as a thumbnail
ffmpeg -y -ss 00:01:23 -i in.mp4 -frames:v 1 -q:v 2 thumb.jpg

# Image + audio into a video (podcast audiogram base)
ffmpeg -y -loop 1 -i cover.png -i audio.mp3 -c:v libx264 -tune stillimage -pix_fmt yuv420p -vf "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2" -c:a aac -shortest audiogram.mp4
```

## 12. Find cut points automatically

```bash
# Silences longer than 0.7 s below -35 dB, printed as silence_start / silence_end
ffmpeg -hide_banner -i in.mp4 -af silencedetect=noise=-35dB:d=0.7 -f null - 2>&1 | grep -E "silence_(start|end)"

# Scene changes (cut points) with timestamps
ffmpeg -hide_banner -i in.mp4 -vf "select='gt(scene,0.35)',showinfo" -f null - 2>&1 | grep -o "pts_time:[0-9.]*"
```

Feed silence ranges into `cut.py --remove`. Shrink each one by about 0.15 s on both sides first so you keep natural breaths instead of jump-cutting mid-syllable.
