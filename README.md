# showcqt-bash

Render a music visualisation over a still image or moving video. `showcqt-encode`
uses FFmpeg's constant-Q transform to place notes on a logarithmic frequency
axis. Choose a scrolling sonogram (`--low`, the default) or mirrored bars
(`--bar`). The visual equaliser does not process the audio sent to the encoder.
The default output is H.264 video with stereo AAC. FLAC audio and lossless
FFV1 video are optional.

## Run from a checkout

No build step. Keep the Python helpers and `profiles/` beside the encoder.
Use Linux with Bash 5+, GNU coreutils, GNU awk, Python 3 and
FFmpeg including FFprobe, `showcqt`, `firequalizer`, `mergeplanes`, libx264
and AAC. For HTTP(S) sources install yt-dlp. The CI target is Ubuntu 24.04
with FFmpeg 6.1; local checks used FFmpeg 9.1. Older versions are unverified.
Generated axes, palettes, sheets, the example and tests need Pillow 9.1+
and DejaVu fonts. Interactive preview needs FFplay and a graphical session.
On Arch/Manjaro use `bash coreutils gawk python ffmpeg python-pillow
ttf-dejavu yt-dlp`. On Ubuntu use `bash coreutils gawk python3 ffmpeg
python3-pil fonts-dejavu-core yt-dlp`.

```bash
 ./showcqt-encode --help
 ./showcqt-encode --quality preview --trim-len 8 cover.png "my track.flac" preview.mp4
 ./showcqt-encode --bar --quality high --vertical cover.png "my track.flac" portrait.mp4
```

Put flags before positional arguments. Without an output path the script uses
the audio basename or sanitised URL title plus `.showcqtlow.mp4` or
`.showcqtbar.mp4`. Existing outputs require `--overwrite`. Use `-o` instead
of a final path, not both. Use `./` for names starting with a dash.

## UK speed garage example

The [example generator](examples/garage.py) creates original sleeve artwork
and renders 01:10-01:22 of **Diamond Cuts - The Elbow Shuffle** (Toucan Music,
TOU355, 2019). It uses the [garage profile](profiles/garage.conf), 24-6144 Hz,
left above right, with a note axis. The comparison and poster sample 01:18.

```bash
 python3 examples/garage.py
 python3 examples/garage.py --benchmark
```

The first command downloads the [source MP3](https://archive.org/details/tou355)
via yt-dlp on a cache miss and writes `examples/the-elbow-shuffle.mp4`,
`examples/the-elbow-shuffle.png` and `examples/the-elbow-shuffle-sheet.png`.
It will not overwrite them. The second command only measures a sample.
The source and renders are not committed.

Music: [Diamond Cuts / Toucan Music](https://www.toucanmusic.com/releases/tou355),
[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/).
The demonstration excerpts and transcodes the track and synchronises it with
new visuals. Keep the attribution and noncommercial terms with the example.
This licence does not apply to the encoder.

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
  `--basefreq` and `--endfreq` set the range in Hz.
- Try `--blur-bg 6 --bg-opacity 0.6` behind busy footage.

### Analysis and pitch

An explicit `--analysis` replaces the DSP part of `--quality`. Change the
encoder speed or CRF without changing the analysis by keeping `--analysis`
and `--fps` fixed. Individual `--tc`, `--window`, `--count` and `--fcount`
settings win over both presets.

| Analysis | Window | Maximum seconds | Transforms/frame | Frequency sampling |
| --- | --- | ---: | ---: | ---: |
| `classic` | original curve | 0.33 | 1 | auto |
| `fast` | adaptive | 0.17 | 1 | 1 |
| `bass` | adaptive | 0.66 | 2 | 2 |
| `detail` | adaptive | 1.00 | 6 | 2 |

`--window adaptive` requests 48 cycles per bin, bounded below by 12 ms and
above by `--tc`. A long bass window can smear a short event. `--attack` is
FFmpeg's CQT attack time in seconds (default 0.033). `--weighting legacy`
attenuates low frequencies; `flat` bypasses that EQ on the analysis path.

`--axis auto` keeps the original artwork for the standard scale and generates
notes for custom ranges, concert pitch or temperament. Force `notes`, `hz`
or `off` explicitly. `--a4 432 --temperament just` positions labels using
A-rooted just ratios; alternatives are `equal` and `pythagorean`. These
settings change the reference grid, not the audio or the logarithmic CQT
bin spacing. Bins above half the source sample rate cannot show signal.

### Colour and channels

- `--stereo mix` uses one analyser. `overlay` screen-blends two analysers.
  `split` places left above right, with a shared axis in bar mode or two
  scaled panels in low mode. `--left-hue` and `--right-hue` imply overlay
  unless split is selected.
- `--palette original` preserves the channel colours. `tide`, `ember`, `neon`
  or one to sixteen comma-separated hex stops such as `00FFAA,FFD166,FF4266`
  colour the visual intensity from low to high frequency. Palettes replace
  channel colours; `--hue` rotates the result.
- `--decay 0.85` retains 85% of a previous peak each frame. `--persistence 3`
  averages three frames. Both operate on the visualisation, not the background.
  Their duration in seconds depends on the frame rate.

### Output formats

| Options | Video | Audio and container |
| --- | --- | --- |
| Default | H.264 8-bit 4:2:0 | AAC 384 kb/s stereo, MP4 |
| `--depth 10` | H.264 10-bit 4:2:0 | AAC, MP4; requires 10-bit libx264 support |
| `--audio flac` | H.264 at selected depth | FLAC, MKV |
| `--archive` | FFV1 10-bit 4:4:4 with slice checksums | FLAC, MKV |

The 10-bit path uses 16-bit RGB screen compositing rather than the legacy
premultiplied overlay. It can look different and does not turn FFmpeg's
8-bit `showcqt` source into a native high-precision analyser. FFV1 preserves
the composited frames, not the source video. FLAC taps the audio before stereo
conversion and stores up to 24-bit integer PCM; floating-point sources are
quantised. It cannot restore information lost in an MP3.

## Plan, compare and render

Choose one workflow per invocation. All except `--dry-run` can fetch URL
media. Preview, estimation and benchmarking use temporary renders.

```bash
 ./showcqt-encode --profile garage --dry-run cover.png track.flac
 ./showcqt-encode --profile garage --sheet 78 cover.png track.flac compare.png
 ./showcqt-encode --profile studio --estimate cover.png track.flac
 ./showcqt-encode --benchmark --quality draft cover.png track.flac
 ./showcqt-encode --preview --analysis bass cover.png track.flac final.mp4
 ./showcqt-encode --archive --analysis detail cover.png track.flac master.mkv
```

- `--dry-run` shows resolved inputs, canvas, analysis bins and output. It
  probes local file duration only. Remote titles and durations stay unknown.
- `--sheet N` compares `fast`, `classic` and `bass` at absolute second N.
  It replaces preset-specific window, timeclamp and sampling settings, keeps
  styling and frame rate fixed and uses up to one second of pre-roll.
  Omit trimming flags. The sheet is not an exact history of all prior frames.
- `--estimate` extrapolates time and size from up to two seconds at the
  selected starting point. Startup, keyframes and scene complexity bias it.
- `--benchmark` adds cumulative stage timings. Each starts a new FFmpeg
  process. These are not isolated filter costs or GPU measurements.
- `--preview` plays up to six seconds with FFplay. Only `y` or `Y` starts
  the requested render; declining or closing stdin leaves no final output.

### Profiles, batch and completion

Use `--profile NAME` first. A file in
`${XDG_CONFIG_HOME:-$HOME/.config}/showcqt-encode/NAME.conf` overrides the
bundled profile of that name. Each line is a render flag with at most one
value. Blank lines and whole-line `#` comments are allowed. No shell
evaluation takes place. See [garage](profiles/garage.conf) and
[studio](profiles/studio.conf). Later command-line settings override the
profile's corresponding options.

`--batch jobs.tsv` goes first, before an optional profile. Each row contains
background, audio and output separated by tabs, with no header. Paths are
relative to the current working directory. Blank lines and rows starting
with `#` are ignored. Jobs run sequentially and stop on failure. Batch mode
rejects duplicate destinations and overwriting. Plan with `--dry-run` first.

```bash
 ./showcqt-encode --batch jobs.tsv --profile garage --dry-run
 ./showcqt-encode --batch jobs.tsv --profile garage
 source ./showcqt-completion.sh
```

Source the completion file in Bash or in Zsh after `compinit`. It completes
flags, named profiles and common option values.

The standalone `showcqtbar-encode` and `showcqtlow-encode` retain the original
`background input [output]` interface and their own rendering defaults.
They need only Bash, common shell utilities and FFmpeg.

## Verify

```bash
 python3 test_render.py
 python3 measure.py classic bass
```

Tests generate synthetic media in temporary storage and check decoded audio,
video timing, spectral peak positions, output protection and URL caching.
The URL test uses only a loopback HTTP server and skips without yt-dlp.
`measure.py` emits JSON for synthetic bass, semitone pairs, a triad, gated
notes, a single-sample impulse and a sweep. Measurements describe rendered
pixels, not the raw transform or a calibrated audio level.
See [project status and measurements](PROJECT_STATUS.md) for coverage and
remaining work.

## Provenance

The standalone scripts and embedded PNG note strips originate in
[Muhammad Faiz's original commit](https://github.com/mfcc64/showcqt-bash/commit/028ea392fec52cce22dee8aceab50c5039255e28).
The combined encoder reuses those strips. The original repository does not
specify a licence. This checkout does not grant new rights to that material.
Confirm terms for both the code and images with the rights holder before
redistributing or assigning a licence.
