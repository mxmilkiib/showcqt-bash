# showcqt-bash

Render a music visualisation over a still image or moving video. `showcqt-encode`
uses FFmpeg's constant-Q transform to place notes on a logarithmic frequency
axis. Choose a scrolling sonogram (`--low`, the default) or mirrored bars
(`--bar`). The visual equaliser does not process the audio sent to the encoder.
Output is H.264 video with stereo AAC, not a lossless audio copy.

## Run from a checkout

No build step. Use Linux with Bash, GNU coreutils, GNU awk, Python 3 and
FFmpeg including FFprobe, `showcqt`, `firequalizer`, `mergeplanes`, libx264
and AAC. For HTTP(S) sources install yt-dlp. The CI target is Ubuntu 24.04
with FFmpeg 6.1; local checks used FFmpeg 9.1. Older versions are unverified.
On Arch/Manjaro the relevant packages are `bash coreutils gawk python ffmpeg`
and optionally `yt-dlp`.

```bash
 ./showcqt-encode --help
 ./showcqt-encode --quality preview --trim-len 8 cover.png "my track.flac" preview.mp4
 ./showcqt-encode --bar --quality high --vertical cover.png "my track.flac" portrait.mp4
```

Put flags before positional arguments. Without an output path the script uses
the audio basename or sanitised URL title plus `.showcqtlow.mp4` or
`.showcqtbar.mp4`. Existing outputs require `--overwrite`. Use `-o` instead
of a final path, not both. Use `./` for names starting with a dash.

## Choose sources

| Arguments after flags | Behaviour |
| --- | --- |
| `cover.png audio.flac [output]` | Local image and audio. The audio can also be a URL. |
| `backdrop.mp4 audio.wav [output]` | Local video, ignoring its soundtrack. By default it loops. |
| `URL [output]` | Download audio and video, select the most saturated of five sampled frames. |
| `--yt-bg URL [output]` | Use moving video from the same URL. Trimming seeks both streams together. |
| `--background URL audio.wav [output]` | Use a separate online background. Add `--yt-bg` for motion. |

A leading URL never changes meaning based on whether the following file exists.
For an independent background, trimming seeks only the track. `--yt-bg`
reduces contrast and holds the final video frame if the track lasts longer.
`--frame-time` is a fallback for failed frame scoring, not a forced selection.

Downloads live under `${XDG_CACHE_HOME:-$HOME/.cache}/showcqt-encode/`.
`--no-cache` bypasses reads and writes, not the download itself. `--print-cmd`
skips the final encode only. It can still download media and select a frame;
temporary paths in its output expire on exit. `--test` uses a fixed external
video and a 30-second draft. For offline tests use `test_render.py` instead.

## Tune the render

- Start with `--quality preview --trim` for a 45-second clip from one third
  into the track. `--trim-start` and `--trim-len` accept fractional seconds.
- Use `--quality good` for the default 1080p60 render. `--quality high` and
  `best` spend more CPU on analysis and compression. Individual options
  override presets regardless of order. `--fps` also accepts `30000/1001`.
- `--res hd|uhd|square` selects 1920x1080, 3840x2160 or 1080x1080.
  `--vertical` swaps dimensions. `--sono-h` takes an even pixel height.
- `--tc` trades time resolution for frequency resolution. `--count` sets
  transforms per frame. `--fcount 0` lets FFmpeg choose horizontal sampling.
  Custom `--basefreq` or `--endfreq` hides the fixed note labels.
- `--left-hue` and `--right-hue` enable separate channel analysers instead
  of global `--hue`. Try `--blur-bg 6 --bg-opacity 0.6` behind busy footage.

The standalone `showcqtbar-encode` and `showcqtlow-encode` retain the original
`background input [output]` interface and their own rendering defaults.
They need only Bash, common shell utilities and FFmpeg.

## Verify

```bash
 python3 test_render.py
```

Tests generate synthetic media in temporary storage and check decoded audio,
video timing, spectral peak positions, output protection and URL caching.
The URL test uses only a loopback HTTP server and skips without yt-dlp.
See [project status and measurements](PROJECT_STATUS.md) for coverage and
remaining work.

## Provenance

The standalone scripts and embedded PNG note strips originate in
[Muhammad Faiz's original commit](https://github.com/mfcc64/showcqt-bash/commit/028ea392fec52cce22dee8aceab50c5039255e28).
The combined encoder reuses those strips. The original repository does not
specify a licence. This checkout does not grant new rights to that material.
Confirm terms for both the code and images with the rights holder before
redistributing or assigning a licence.
