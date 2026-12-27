# showcqt-bash project status - 2026-12-26

**The combined encoder and both standalone commands are now versioned.**
The branch includes [usage instructions](README.md), automated render
tests, CI configuration and a [GitHub Pages project page](https://mxmilkiib.github.io/showcqt-bash/)
published from `docs/` on `master`. Upstream licensing remains the main
unresolved distribution question.

## Upstream check

Before this work, local `master`, [the fork](https://github.com/mxmilkiib/showcqt-bash)
and [the original project](https://github.com/mfcc64/showcqt-bash) shared the same
[single commit](https://github.com/mfcc64/showcqt-bash/commit/028ea392fec52cce22dee8aceab50c5039255e28).
Both GitHub repositories reported a last push on 2018-12-27, only `master`,
no tags and no open issues or pull requests. There is nothing to merge.
GitHub lists no licence for the parent. No explicit TODO or FIXME entries
turned up in the active scripts. The backlog below comes from this assessment.

## What runs

| Entry point | Working tree | Purpose |
| --- | --- | --- |
| [showcqtbar-encode](showcqtbar-encode) | Standalone | Reflected bars, 1080p60, image and audio arguments |
| [showcqtlow-encode](showcqtlow-encode) | Standalone | Bars plus a 120 px sonogram, 1080p60 |
| [showcqt-encode](showcqt-encode) | Primary CLI | Waterfall, shallow sonogram and bar modes, URL cache, still/live video, previews, stereo controls, HD/QHD/UHD/square and portrait, TSV and YouTube playlist batching |

All three use Bash and FFmpeg with `showcqt`, `firequalizer`, libx264 and
AAC. The combined script also needs FFprobe, Python 3, GNU awk and standard
Unix utilities. URL downloads need yt-dlp. Pillow and DejaVu fonts support
generated artwork. Optional waterfall effects use NumPy. See [CLI help](showcqt-encode#L71-L223).
The combined low preset is not visually identical to the legacy one: at HD
it defaults to a 180 px sonogram and one transform per frame instead of three.

The [output guard](showcqt-encode#L566-L601) numbers an existing output as
`name-1` before its final extension during [output selection](showcqt-encode#L956-L986).
`--no-auto-rename` restores fail-fast behaviour, while `--overwrite` replaces the
existing file. Batch manifests keep their stricter duplicate and existing-output
checks. `--print-cmd` skips the final encode, not URL preparation. Running without
arguments prints the help text. Missing positional and option arguments are named
in the error rather than folded into a generic usage failure.

The `--playlist` workflow is dispatched beside `--batch` in the
[workflow parser](showcqt-encode#L227-L248). The
[playlist expander](showcqt_jobs.py#L115-L156) uses yt-dlp's flat playlist output
with JSON-encoded fields, preserving original playlist indices while avoiding a
large intermediate JSON document. The [runner](showcqt_jobs.py#L159-L217) applies
`--playlist-items`, writes numbered and sanitised titles beneath `--output-dir`,
uses ordinary collision numbering, validates shared render flags once and
continues after isolated item failures before reporting a nonzero summary.
Black remains the default; `--bg` and `--yt-bg` use each entry's own video,
while `--background` supplies one shared background.

Generated black is the default background. [Positional parsing](showcqt-encode#L494-L525)
treats one local or remote positional input as the audio. `--bg` restores the
positional `BACKGROUND AUDIO [OUTPUT]` form, `--background` supplies an explicit
background without `--bg`, and `--yt-bg` selects moving video. `--no-bg` cancels
an earlier `--bg` and still rejects explicit background selection. In black mode
the [download path](showcqt-encode#L976-L985) fetches no video and performs no
frame selection. FFmpeg's colour source provides the canvas at the output rate
through the [normal input graph](showcqt-encode#L1419-L1423), with [square
pixels](showcqt-encode#L1150-L1154) and without a background-scaling pass.

## Repairs and evidence

- Reconstructed the bar script's missing 89-line prefix using the matching
  Git version and February backup. The surviving tail was intact. Relative
  to upstream, the usage name, input selection, plane mapping and removal of `afifo` differ.
- Removed the unavailable `afifo` filter from both legacy graphs. All three
  scripts now select video from input 0 and audio from input 1, even when the
  background has its own soundtrack.
- Fixed the [stereo graph](showcqt-encode#L1223-L1245): each channel now feeds
  its own stereo pair instead of asking `amerge` for an unconnected input.
  Derived the mirror crop from the target height to avoid two extra portrait rows.
- Made individual flags override quality presets in either order, honoured
  low-mode `--count`, fixed `--test` option handling and added usage errors.
  Trimmed single-URL live backgrounds now seek with the audio. Progress uses
  the clip duration and handles FFmpeg's carriage returns.
- Made title lookup metadata-only, disabled playlist expansion and stopped
  failed yt-dlp calls before they could populate the cache.
- Disabled FFmpeg's interactive stdin control in the [main render](showcqt-encode#L1487-L1488),
  matching the auxiliary encodes; pasted text can no longer be interpreted as
  filter commands. The generated command is checked in the
  [argument test](test_render.py#L143-L146).
- Ubuntu 24.04's FFmpeg 6.1 did not terminate the infinite-background graph
  through output `-shortest`. Filter-level `shortest=1` in the
  [compositing graph](showcqt-encode#L1341-L1360) now ends it at spectrum EOF.
  Live backgrounds use [tpad frame cloning](showcqt-encode#L1123-L1132),
  preserving the documented final-frame behaviour when the backing video is
  shorter than the audio.
- GNU awk 5.2.1 aborts if a failed regex capture is read from FFmpeg's initial
  `time=N/A` progress record. The [progress parser](showcqt-encode#L1535-L1568)
  now reads numeric captures only after successful matches.
- Very low frame rates can make the `showcqt` audio step exceed its FFT buffer,
  triggering the indexing bug fixed upstream after Ubuntu's FFmpeg 6.1 build.
  The [rate calculation](showcqt-encode#L707-L725) internally uses the lowest
  safe multiple of the requested rate, then [downsamples the analysis frames](showcqt-encode#L1363-L1374)
  to the requested output rate. The same compensation applies to the
  [effects analysis input](showcqt-encode#L1275-L1281).

**Verified locally with FFmpeg n9.1 and GNU awk 5.4.2, and in an Ubuntu
24.04 container with FFmpeg 6.1.1 and GNU awk 5.2.1:**

| Check | Result |
| --- | --- |
| Bash syntax for all three scripts and `git diff --check` for tracked edits | Passed |
| Both legacy scripts with a video background carrying audio | 0.15 s bounded FFmpeg runs passed using the null muxer |
| Combined low with cached live video, cached still, and bar with split hue | FFprobe confirmed 1920x1080, 1080x1080 and 1080x1920 respectively, H.264 at 24 fps and AAC, 0.5 s each |
| Missing arguments, unknown flag, bad resolution, preset overrides, simulated downloader failure | Expected errors or requested values |

Those initial MP4 checks used in-memory output. Follow-up tests wrote real MP4
files to temporary storage. [Sixteen integration tests](test_render.py#L73-L539)
cover decoded tone frequency, short and silent backgrounds, mono input,
black-background input modes, spectral placement, output numbering and strict
collision handling, sheets, offline plans, 10-bit black levels, stereo separation,
decoded FLAC equality, waterfall colour/history behaviour, waterfall effects,
configurable stereo colours, peak tinting, scaled effects rendering and yt-dlp
requests to a local server. The URL test confirms that the black default caches
audio but no video, while `--bg` uses the video artifact. The
[playlist tests](test_render.py#L415-L508) use a fake yt-dlp executable to check
flat metadata expansion, per-item backgrounds, playlist item selection,
collision numbering, Matroska extension selection, profile ordering, strict
failures and continuation to later items. The
[YouTube test](test_render.py#L247-L300) verifies QHD and UHD dimensions,
High-profile H.264, 8-bit 4:2:0, 48 kHz AAC-LC, half-second keyframes, at most
two consecutive B-frames, faststart ordering, version-1 CTS offsets, preserved
timing edit lists and immediate decoded audio onset; invalid YouTube
combinations are rejected. The [CI workflow](.github/workflows/render.yml)
targets Ubuntu 24.04. The first hosted run of the pre-compatibility tree was
cancelled after the render tests hung; the compatibility tree then passed
[hosted Render checks](https://github.com/mxmilkiib/showcqt-bash/actions/runs/51994825123)
with the preceding 14-test suite in addition to the matching local container.
The tests do not need external downloads.

Additional local checks:

- Portrait UHD preview: 2160x3840, 24 fps, 0.292 s video and 0.300 s audio.
- Three-minute synthetic track: square at 2 fps, audio and video both 180.000 s.
- Short frame checksum sequences matched before and after the plane mapping
  and graph refactor in all four paths (two combined, two standalone).
- Existing media, backups and local renders remain outside version control.
- Two-job batch with spaces in filenames, rejection of existing destinations,
  Bash/Zsh completion candidates and declining a preview with dummy SDL
  drivers passed. Graphical playback has not been assessed interactively.
- A live yt-dlp smoke check expanded one entry from a YouTube Mix through
  `--playlist-items 5`, preserved playlist number 005, canonicalised the watch
  URL and printed a black-background dry-run plan without downloading media.
  Mix ordering is dynamic, so the checked fixture remains the fake downloader.
- Manual 2560x1440 waterfall and 3840x2160 frame inspection confirmed that the
  generated note strip, dotted guides, stereo colours and centred panels scale
  without cropping. The automated codec checks are above; visual motion at UHD
  and a hosted YouTube upload remain untested.

## Prioritised backlog

| Priority | Work | Done when |
| --- | --- | --- |
| P0 - complete | Version combined encoder and legacy fixes. | [Ignore rules](.gitignore) exclude local snapshots, video-ID downloads and default renders. |
| P1 - complete | Disambiguate [URL arguments](showcqt-encode#L494-L525) and protect outputs. | Explicit `--background`, `-o`, automatic numbering, `--no-auto-rename` and `--overwrite`; [tests](test_render.py#L120-L166) reject aliases, strict collisions and accidental replacement. |
| P1 - complete | Add YouTube playlist batching. | [Flat expansion](showcqt_jobs.py#L115-L156) preserves playlist indices; [sequential jobs](showcqt_jobs.py#L159-L217) support item selection, per-item or shared backgrounds, numbered collisions and failure summaries. |
| P1 - complete | Run automated checks on another FFmpeg version. | The local host and Ubuntu 24.04/FFmpeg 6.1 container pass all 16 tests. |
| P1 - external | Obtain permission covering the original code and embedded PNGs. | [Provenance](README.md#provenance) recorded. No upstream licence found. No contact or licence grant assumed. |
| P2 - complete | Exercise short videos, missing streams, fresh downloads, interrupted cache entries and bypass. | [Cache publication](showcqt-encode#L847-L892) uses same-filesystem renames and stream checks. No unrelated fallback video. |
| P2 - complete | Check UHD, long tracks, unequal lengths, mono, custom ranges and invalid dimensions. | Validate before download. Use exact FFmpeg defaults and [generate calibrated axes](showcqt-encode#L1179-L1190) for custom ranges. |
| P3 - complete | Keep legacy commands standalone. Replace deprecated `mergeplanes` mapping and consolidate the primary graph. | Short reference checksums match. |

## Precision experiments

**Original timeclamp sweep.** At HD the
default ten-octave display spans 16 pixels per semitone. The following
observations use 1.5 s sine waves on black, `--bar --quality preview`,
sampling at 0.75 s. Values count columns reaching 90% of the maximum summed
luminance in the 16 rows immediately above the axis.

| `--tc` (seconds) | 55 Hz width (px) | 440 Hz width (px) |
| --- | ---: | ---: |
| 0.17 | 38 | 14 |
| 0.33 (default) | 23 | 8 |
| 0.66 | 16 | 6 |
| 1.00 | 13 | 4 |

At 55 Hz, 0.66 s narrowed the bright region to one semitone, but also reduced
its peak luminance. This measures the rendered image, not the transform's
true resolving power. This motivated a separate analysis preset, not a
global change in defaults.

**Follow-up:** [measure.py](measure.py#L20-L62) uses a different signal
level, time sample and strip reduction. Compare columns within this table,
not absolute widths with the earlier sweep. Both runs used legacy weighting,
30 fps, a black background and the preview encoder.

| Rendered metric | Classic | Bass |
| --- | ---: | ---: |
| 55 Hz width at 90% brightness | 16 px | 12 px |
| 55 Hz level at expected column (8-bit) | 49 | 35 |
| Dip between 55 Hz and the next semitone | 0% | 10.9% |
| 440 Hz gate onset offset / tail | 33 / 33 ms | 33 / 33 ms |
| Single-sample impulse tail at boosted gamma | 100 ms | 167 ms |
| Mean sweep peak error | 11.42 px | 12.92 px |

The bass preset produced a visible dip between adjacent tones, but the
impulse lasted two frames longer and the sweep tracked slightly worse.
The level difference matters. The next precision experiment should match
brightness and repeat over multiple starting phases and sample rates.

The [axis generator](showcqt_art.py#L23-L64) draws logarithmic ticks and
prioritises A and C labels. The standard auto scale retains the original PNGs.
The [peak-position test](test_render.py#L97-L118) measures placement without
relying on the label pixels. [Network-free plans](showcqt-encode#L789-L828)
and [contact sheets](showcqt-encode#L1427-L1465) implement the preview work.

## Real track and performance

The [UK speed garage example](README.md#uk-speed-garage-example) uses a
12-second section of Diamond Cuts' *The Elbow Shuffle* selected for strong
28-100 Hz energy. Dominant one-second bins varied from about 39 to 77 Hz.
The first render exposed sub-bass attenuation in the legacy EQ. The garage
profile now uses flat weighting; both renders had identical decoded audio
hashes. The original split stereo MP4 decoded without error: 1920x1080, 360 frames, 30 fps,
12.000 s each of video and audio, 3,113,406 bytes.

The project page now uses the same licensed passage across seven four-second
loops: reference waterfall, phosphor, waterfall detail, garage bar, low ember,
square waterfall and portrait neon bar. Landscape loops are 960x540, the square
loop 540x540 and the portrait loop 540x960; together the seven videos occupy
about 1.30 MiB. Posters and stills carry the same CC BY-NC attribution. The
browser starts muted playback only while a video is near the viewport and pauses
it off screen, while `prefers-reduced-motion` leaves playback under manual control.

The [waterfall example](profiles/waterfall.conf) now uses the same excerpt
at 60 fps and the original 1920x48 double-sided note strip, as in the
[Punkadiddle reference](https://www.youtube.com/watch?v=bVU_mnHizgo).
The older local renders used 120 or 180 rows of history. This layout uses 516 rows below the notes,
with one spectrum above instead of a reflected second channel. The decoded
AAC matches the split example. A [channel test](test_render.py#L311-L343)
checks that a stopped left tone remains orange near the bottom while its
live peak disappears, a new right tone appears blue at the top and balanced
energy stays white.

The [phosphor preset](profiles/phosphor.conf) rendered the same section at
1920x1080, 60 fps (720 frames, 12.000 seconds on both streams) at about
0.69x playback speed on this machine. Decoded audio matched the waterfall
example. The [effects test](test_render.py#L345-L365) checks an inverted
tone against shared and one-sided tones, active octave lights, history
attenuation and the optional readout. The [effects guide](README.md#waterfall-effects)
describes the limits of pitch and phase estimation.

The youtube-musical-spectrum comparison adopted configurable stereo endpoint
colours, spectral peak tinting with a cosine-squared low-frequency fade, and
reduced internal effects resolution. The offline implementation exposes one
uniform `--render-scale` rather than independent browser canvas axes. At 50%,
a four-second 1080p20 preview using contour, bloom, phosphor and reactive
notes took 0.86 s locally versus 2.01 s at 100%, while retaining 1920x1080
output dimensions and approximately the same waterfall speed. This is a
deliberate quality/CPU trade-off rather than free precision. The
[colour, peak and scale test](test_render.py#L367-L405) checks endpoint
hues, tint placement, range fade-out, output dimensions and history speed.

Peak detection also had to account for analysis precision. The optional
renderer analyses at unity gain rather than the stock 19x display
gain, avoiding the clipped plateaus that otherwise obscure local maxima.
FFmpeg's `showcqt` filter only emits 8-bit output formats; wider pixel
formats are conversions and do not add numerical precision. Unity gain
preserves the loud-end shape and gives stable peak positions without changing
the encoded soundtrack. Hue rotation, browser
microphone/visibility controls, coordinate lines and real-time
frame-interval controls were not adopted. Independent scale axes and
upstream bar-scale modes remain possible follow-ups; compression and tilt
already cover part of the latter need.

The [YouTube mode](README.md#output-formats) adds QHD as an explicit canvas
and constrains H.264/AAC output towards YouTube's recommended upload shape:
High profile, CABAC, 8-bit 4:2:0, at most two consecutive B-frames and a
closed GOP half the frame rate long. Audio becomes 48 kHz AAC-LC; the MP4 uses
faststart and version-1 negative CTS offsets. YouTube's simplified no-edit-list
guidance is not followed literally because those small edit lists preserve AAC
priming and initial B-frame timing; removing them measurably delays decoded
audio and can misrepresent initial video timing. The mode defaults to the
existing `high` quality preset unless a quality is explicit or supplied by a
profile. It deliberately does not impose
YouTube's reference bitrates: YouTube says no bitrate limit is required, while
CRF adapts to the black backgrounds and variable spectral complexity of these
renders. Raising vertical resolution increases compression detail but not the
transform's frequency resolution.

One local two-second sample with the garage profile and CRF 19:

| Cumulative stage | Wall time |
| --- | ---: |
| Audio and weighting | 0.054 s |
| Include split CQT and styling | 0.733 s |
| Include compositing and colour conversion | 0.982 s |
| Include video/audio encoding and muxing | 1.140 s |

Each stage starts a new process. The sample predicted 6.8 s and 4.51 MiB;
the final run reported 2.47x playback speed (about 4.9 s) and 2.97 MiB.
Short samples overrepresent startup and keyframes. Profile the two CQT
instances and the palette pass separately before prioritising GPU encoding.
No hardware acceleration claim follows from these CPU timings.

## Duplication relevant to maintenance

- The embedded PNG payloads are identical per mode: [legacy bar](showcqtbar-encode#L15-L57)
  and [combined bar/waterfall](showcqt-encode#L1002-L1046), [legacy low](showcqtlow-encode#L15-L55)
  and [combined low](showcqt-encode#L1048-L1090). The two images differ.
- The equaliser blocks are identical in [bar](showcqtbar-encode#L59-L66),
  [low](showcqtlow-encode#L57-L64) and [combined](showcqt-encode#L1101-L1109).
- All three modes use [one combined graph](showcqt-encode#L1362-L1374)
  with an optional mirror stack. Only the stack differs between the
  legacy [bar](showcqtbar-encode#L120-L141)
  and [low](showcqtlow-encode#L105-L125) graph assembly, not their CQT settings.
