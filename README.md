# showcqt-bash

Render a music visualisation over generated black, a still image or moving
video. Black is the default. `showcqt-encode` uses FFmpeg's constant-Q
transform to place notes on a logarithmic frequency axis. Choose a centred
waterfall (`--waterfall`), a shallow sonogram (`--low`, the CLI default),
or mirrored bars (`--bar`).
The visual equaliser does not process the audio sent to the encoder.
The default output is H.264 video with stereo AAC. FLAC audio and lossless
FFV1 video are optional. See the [project page](https://mxmilkiib.github.io/showcqt-bash/)
for a visual overview.

## Screenshots

![Centred waterfall visualisation with note strip and descending history](docs/screenshots/waterfall.png)

The centred waterfall: shared stereo energy in white, left-only energy in
orange and right-only energy in blue.

![Phosphor waterfall with luminous contours and reactive notes](docs/screenshots/phosphor.png)

The phosphor profile: a fine spectral contour, reactive note strip, stereo
colour and four seconds of gently fading history.

![Fast, classic and bass analysis presets at the same timestamp](docs/screenshots/waterfall-presets.png)

A contact sheet comparing the fast, classic and bass analysis presets at the
same timestamp. The bass preset separates low-frequency detail more clearly,
at the cost of longer transient tails.

All three stills show 01:10-01:22 of Diamond Cuts' *The Elbow Shuffle*,
used under CC BY-NC 4.0. See the [example](#uk-speed-garage-example) below.

## Run from a checkout

No build step. Keep the Python helpers and `profiles/` beside the encoder.
Use Linux with Bash 5+, GNU coreutils, GNU awk, Python 3 and
FFmpeg including FFprobe, `showcqt`, `firequalizer`, `mergeplanes`, libx264
and AAC. For HTTP(S) sources install yt-dlp. The CI target is Ubuntu 24.04
with FFmpeg 6.1; local checks used FFmpeg 9.1. Older versions are unverified.
Generated axes, palettes, sheets, the example and tests need Pillow 9.1+
and DejaVu fonts. Waterfall effects and their tests also need NumPy.
Interactive preview needs FFplay and a graphical session.
On Arch/Manjaro use `bash coreutils gawk python ffmpeg python-pillow python-numpy
ttf-dejavu yt-dlp`. On Ubuntu use `bash coreutils gawk python3 ffmpeg
python3-pil python3-numpy fonts-dejavu-core yt-dlp`.

```bash
 ./showcqt-encode --help
 ./showcqt-encode track.flac black.mp4
 ./showcqt-encode --profile waterfall --bg cover.png track.flac waterfall.mp4
 ./showcqt-encode --profile waterfall --res qhd --youtube --quality high --bg cover.png track.flac youtube-1440p.mp4
 ./showcqt-encode --quality preview --trim-len 8 --bg cover.png "my track.flac" preview.mp4
 ./showcqt-encode --bar --quality high --vertical --bg cover.png "my track.flac" portrait.mp4
```

Put flags before positional arguments. Without an output path the script uses
the audio basename or sanitised URL title plus `.showcqtlow.mp4`,
`.showcqtwaterfall.mp4` or `.showcqtbar.mp4`. Existing outputs are numbered
`name-1.mp4`, `name-2.mp4` and so on rather than overwritten. Use
`--no-auto-rename` to fail on an existing output or `--overwrite` to replace
it. Use `-o` instead of a final path, not both. Use `./` for names starting
with a dash.

## UK speed garage example

The [example generator](examples/garage.py) renders 01:10-01:22 of
**Diamond Cuts - The Elbow Shuffle** (Toucan Music, TOU355, 2019).
The default [waterfall profile](profiles/waterfall.conf) uses a plain dark
background with only the original note strip as text. `--titles` adds
the track name and artist. `--style garage` keeps the earlier
[split stereo layout](profiles/garage.conf) and groove artwork.

```bash
 python3 examples/garage.py
 python3 examples/garage.py --style waterfall-detail
 python3 examples/garage.py --style phosphor
 python3 examples/garage.py --titles
 python3 examples/garage.py --style garage
 python3 examples/garage.py --benchmark
```

The first command downloads the [source MP3](https://archive.org/details/tou355)
via yt-dlp on a cache miss and writes `examples/the-elbow-shuffle-waterfall.mp4`,
`examples/the-elbow-shuffle-waterfall.png` and `examples/the-elbow-shuffle-waterfall-sheet.png`.
The stills sample 01:18. Each style and title setting gets separate filenames.
Existing renders are not overwritten. `--benchmark` only measures a sample.
Credits and licensing are in the MP4 comment and PNG descriptions rather than
on the artwork. The source and generated example outputs are not committed;
the curated copies under `docs/screenshots/` are documentation assets.

Music: [Diamond Cuts / Toucan Music](https://www.toucanmusic.com/releases/tou355),
[CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/).
The demonstration excerpts and transcodes the track and synchronises it with
new visuals. Keep the attribution and noncommercial terms with the example.
This licence does not apply to the encoder.

## Choose sources

| Arguments after flags | Behaviour |
| --- | --- |
| `audio.flac [output]` | Local audio over generated black. This is the default input form. |
| `URL [output]` | Download audio only and render over generated black. |
| `--bg cover.png audio.flac [output]` | Local image background. The audio can also be a URL. |
| `--bg backdrop.mp4 audio.wav [output]` | Local video background, ignoring its soundtrack. By default it loops. |
| `--bg URL [output]` | Download audio and video, then select the most saturated of five sampled frames. |
| `--yt-bg URL [output]` | Use moving video from the same URL. Trimming seeks both streams together. |
| `--background PATH_OR_URL audio.wav [output]` | Use a separate local or online background; no `--bg` is needed. Add `--yt-bg` for URL motion. |
| `--no-bg audio.wav [output]` | Explicitly use generated black, cancelling an earlier `--bg` setting. |

A leading URL never changes meaning based on whether the following file exists.
`--background` and `--yt-bg` enable background use themselves; `--bg` selects
the positional background form. `--no-bg` cancels `--bg` but cannot be combined
with `--background` or `--yt-bg` unless a later `--bg` restores background use.
For an independent background, trimming seeks only the track. `--yt-bg`
reduces contrast and holds the final video frame if the track lasts longer.
Background blur, brightness, contrast, vignette and frame-selection settings
have no effect over generated black. `--frame-time` is a fallback for failed
frame scoring, not a forced selection.

Downloads live under `${XDG_CACHE_HOME:-$HOME/.cache}/showcqt-encode/`.
`--no-cache` bypasses reads and writes, not the download itself. `--print-cmd`
skips the final encode only. It can still download media and select a frame;
temporary paths in its output expire on exit. `--dry-run` downloads no media,
although expanding a playlist still requires playlist metadata. `--test` uses
a fixed external URL and a 30-second draft. For offline tests use
`test_render.py` instead.

## Tune the render

- Start with `--quality preview --trim` for a 45-second clip from one third
  into the track. `--trim-start` and `--trim-len` accept fractional seconds.
- Use `--quality good` for the default 1080p60 render. `--quality high` and
  `best` spend more CPU on analysis and compression. Individual options
  override presets regardless of order. `--fps` also accepts `30000/1001`.
  Very low frame rates are analysed at a safe multiple before downsampling,
  avoiding an older `showcqt` indexing failure at the cost of extra CPU.
- `--res hd|qhd|uhd|square` selects 1920x1080, 2560x1440, 3840x2160 or
  1080x1080. `--vertical` swaps dimensions. `--sono-h` takes an even pixel
  height.
- `--tc` trades time resolution for frequency resolution. `--count` sets
  transforms per frame. `--fcount 0` lets FFmpeg choose horizontal sampling.
  `--basefreq` and `--endfreq` set the range in Hz.
- Generated black gives maximum spectral contrast by default. With `--bg`,
  try `--blur-bg 6 --bg-opacity 0.6` behind busy footage.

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

- `--waterfall` puts the live spectrum above the full note strip, with new
  history rows directly below it scrolling down to the bottom. At HD the
  layout is 516 + 48 + 516 pixels, with dotted guides above and below
  the notes. The default stereo analysis shows equal
  left/right energy in white, left-only in orange and right-only in blue.
  Intermediate colours indicate imbalance, not phase or stereo correlation.
  Keep the original palette, range and axis for this look. The waterfall
  profile writes three rows per frame at 60 fps, showing about 2.9 seconds
  of history once filled. `--sono-h` overrides the centred layout.
- [Waterfall detail](profiles/waterfall-detail.conf) keeps the same guides,
  pitch scale and stereo colours. It uses the adaptive bass preset, lifts
  quiet harmonics with higher gamma and writes two rows per frame for 4.3
  seconds of history at HD 60 fps. Compare it with the standard waterfall
  on sustained bass and fast percussion before choosing a preset.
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

### Waterfall effects

Try the [phosphor profile](profiles/phosphor.conf) for a fine outline,
short trails, reactive notes and four seconds of fading history. It leaves
the phase cue and frequency readout off. For individual effects, start with
`--waterfall` or `--profile waterfall-detail` and add only the desired flags.

```bash
 ./showcqt-encode --profile phosphor --trim-start 70 --trim-len 12 --bg cover.png track.flac trace.mp4
 ./showcqt-encode --profile waterfall-detail --phase --stereo-boost 1.5 --bg cover.png track.flac stereo.mp4
 ./showcqt-encode --waterfall --contour 0.9 --fill 0.6 --reactive-notes --history 5 --bg cover.png track.flac notes.mp4
 ./showcqt-encode --waterfall --peaks 0.8 --peak-color ff00ff --render-scale 50 --bg cover.png track.flac peaks.mp4
```

| Flag | Effect |
| --- | --- |
| `--contour 0.95` | Emphasise the live spectral boundary, 0-1. |
| `--fill 0.65` | Gradient strength under the trace, 0-1. Use 0 with a contour for line only. Default 1. |
| `--bloom 0.55` | Soft glow around bright spectrum features, 0-1. |
| `--phosphor 0.07` | Trail half-life in seconds, 0-3. Unlike `--decay`, this affects only the upper panel. |
| `--stereo-boost 1.7` | Increase orange/blue contrast, 0-5. Default 1; 0 makes channel levels neutral. |
| `--left-color ff9400` | Left-channel endpoint as RRGGBB. The default is approximately the original orange. |
| `--mid-color ffffff` | Shared stereo colour as RRGGBB. Default white. |
| `--right-color 006bff` | Right-channel endpoint as RRGGBB. The default is approximately the original blue. |
| `--peaks 0.8` | Blend local spectral peaks towards the peak colour, 0-1. Default 0. |
| `--peak-range 72` | Semitones up from the lowest bin across which peak tinting fades, 0-120. |
| `--peak-color ff00ff` | Peak tint as RRGGBB. Default white, which mainly neutralises channel-coloured peaks. |
| `--phase` | Mark strong opposition in magenta. Adds a second mid/side analysis. |
| `--reactive-notes` | Dim idle notes and illuminate the nearest note cells, including the dots. |
| `--note-release 0.18` | Note half-life in seconds, 0-5. Implies reactive notes. Default 0.2. |
| `--octaves` | Tint active notes mint when a neighbour one octave away is also active. Implies reactive notes. |
| `--fundamental` | Show one estimated frequency in the top left. No label during silence. |
| `--history 4` | Seconds from the strip to the bottom, 0.1-60. Defaults to panel height divided by fps and count. |
| `--fade 0.62` | Attenuate older rows progressively, 0-1. At 1 the last row fades to black. |
| `--transients 0.45` | Emphasise rapid rises relative to sustained energy in the history, 0-1. |
| `--compression 75` | Logarithmic display intensity, 0-1000. Zero uses the usual 19x display gain. |
| `--tilt 1.5` | Visual gain in dB/octave relative to 440 Hz, -6 to 6. Positive values lift treble relative to bass. |
| `--render-scale 50` | Internal effects resolution as a percentage, 30-100. Output dimensions are unchanged; lower values are faster and softer. Default 100. |

All effects require `--waterfall`, `--stereo mix` and `--palette original`
(the latter two are defaults). Any effect flag selects the optional
[renderer](showcqt_waterfall.py), even at zero. Omit the flags for the
original FFmpeg-only rendering path. The effects renderer decodes local or
cached audio separately for analysis and uses RGB screen blending. Analysis
uses unity gain, avoiding the clipped plateaus caused by the usual 19x
display gain. FFmpeg's `showcqt` output is 8-bit even when converted to a
wider pixel format, so conversion alone cannot add numerical precision.
Allow extra CPU time. The output audio does not pass through the effects.

At `--render-scale` below 100, the spectrum, note artwork and waterfall are
all softened by the final upscale. Automatic frequency oversampling is
reduced to one kernel per internal bin; an explicit `--fcount` is respected.
Reduced-scale waterfall timing is preserved by pooling rows. Independently,
explicit `--history` resampling repeats rows or pools peaks when multiple
samples share a row. It doesn't create extra time resolution. The phase cue
compares side and mid power per bin, not absolute phase angle. Note lights show spectral
energy, including overtones, not a transcription. The pitch estimate scores
observed peaks from 27 to 1800 Hz with harmonic support. It can jump between
notes in a mix or miss a fundamental that isn't itself audible.

### Output formats

| Options | Video | Audio and container |
| --- | --- | --- |
| Default | H.264 8-bit 4:2:0 | AAC 384 kb/s stereo, MP4 |
| `--youtube` | H.264 High profile 8-bit 4:2:0, closed GOP, at most two B-frames | AAC-LC 384 kb/s stereo at 48 kHz, faststart MP4 with negative CTS offsets |
| `--depth 10` | H.264 10-bit 4:2:0 | AAC, MP4; requires 10-bit libx264 support |
| `--audio flac` | H.264 at selected depth | FLAC, MKV |
| `--archive` | FFV1 10-bit 4:4:4 with slice checksums | FLAC, MKV |

`--youtube` follows [YouTube's recommended upload encoding
settings](https://support.google.com/youtube/answer/1722171). It selects
`--quality high` unless another quality is explicit or supplied by a profile.
It forces High profile even with faster presets, CABAC entropy coding and the
8x8 transform, permits at most two consecutive B-frames and uses a closed GOP
half the frame rate long. At 60 fps this is 30 frames and at 30 fps 15;
fractional rates round to the nearest whole frame, so `30000/1001` uses 15.
Audio is resampled to 48 kHz AAC-LC. The muxer uses faststart and negative
CTS offsets. YouTube also asks for no edit lists, but those lists are the
standard MP4 mechanism for AAC priming and initial B-frame timing. They are
retained rather than starting decoded audio about 21 ms late, and they
represent initial B-frame timing exactly. Output is restricted to 8-bit 4:2:0
AAC in `.mp4`; `--archive`, FLAC, 10-bit output and comparison sheets are
rejected. `--vertical` can produce 1440x2560 or 2160x3840 uploads.

The mode does not impose YouTube's reference bitrates or a maximum rate.
YouTube states that no bitrate limit is required; its tables are reference
values for typical uploads. CRF remains quality-based, which suits
black-background visualisations whose bitrate varies with spectral complexity.
Use a lower `--crf` if compression artefacts are visible. Higher resolution
does not improve the CQT's frequency resolution; it gives fine contours, note
artwork and waterfall detail more pixels and normally makes a higher-bitrate
YouTube processing tier available. YouTube still recompresses every upload.

UHD has four times as many pixels as HD, and QHD about 1.8 times. Frequency
analysis, compositing, optional effects and x264 all cost more. A minimal
UHD frame required about 670 MiB of resident memory locally. Iterate with
`--quality preview --trim-len 8` before a full upload-quality render,
especially with `--profile phosphor` or other waterfall effects.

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
 ./showcqt-encode --profile garage --dry-run --bg cover.png track.flac
 ./showcqt-encode --profile garage --sheet 78 --bg cover.png track.flac compare.png
 ./showcqt-encode --profile studio --estimate --bg cover.png track.flac
 ./showcqt-encode --benchmark --quality draft --bg cover.png track.flac
 ./showcqt-encode --preview --analysis bass --bg cover.png track.flac final.mp4
 ./showcqt-encode --archive --analysis detail --bg cover.png track.flac master.mkv
```

- `--dry-run` shows resolved inputs, canvas, analysis bins and output. It
  probes local file duration only. Remote titles and durations stay unknown.
- `--sheet N` compares `fast`, `classic` and `bass` at absolute second N.
  It replaces preset-specific window, timeclamp and sampling settings, keeps
  styling and frame rate fixed and uses up to one second of pre-roll,
  or enough to fill the slowest waterfall when that history is available.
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
evaluation takes place. See [waterfall](profiles/waterfall.conf),
[garage](profiles/garage.conf) and
[studio](profiles/studio.conf). Later command-line settings override the
profile's corresponding options.

`--batch jobs.tsv` goes first, before an optional profile. Each row contains
background, audio and output separated by tabs, with no header. Paths are
relative to the current working directory. Blank lines and rows starting
with `#` are ignored. Jobs run sequentially and stop on failure. Batch mode
keeps stricter fail-fast output checking, rejecting duplicate or existing
destinations rather than numbering them. Plan with `--dry-run` first.

`--playlist URL` also goes first. It expands a YouTube playlist with yt-dlp,
then renders the selected entries sequentially. Generated black is the
default. Add `--bg` for each video's selected still or `--yt-bg` for each
moving video; `--background PATH_OR_URL` instead uses one shared background.
Outputs are numbered by playlist position and sanitised title, such as
`001_First_Song.mp4`. Existing outputs follow the usual automatic numbering
rather than overwriting. `--output-dir DIR` selects a directory and
`--playlist-items SPEC` passes yt-dlp's index selection, such as `1:10,15`.
Render flags are validated once before the batch. Entries that cannot be
expanded are skipped; individual render failures are reported and later
entries still run, with a nonzero exit if anything failed. `--dry-run`
prints the per-item plans without downloading media. Single-output,
interactive, benchmarking, overwrite and contact-sheet workflows are not
meaningful across a playlist and are rejected.

```bash
 ./showcqt-encode --batch jobs.tsv --profile garage --dry-run
 ./showcqt-encode --batch jobs.tsv --profile garage
 ./showcqt-encode --playlist 'https://www.youtube.com/playlist?list=...' \
   --profile waterfall --output-dir renders --playlist-items 1:10 --dry-run
 ./showcqt-encode --playlist 'https://www.youtube.com/playlist?list=...' \
   --profile waterfall --output-dir renders --playlist-items 1:10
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
