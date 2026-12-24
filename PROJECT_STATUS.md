# showcqt-bash project status - 2026-12-24

**The combined encoder and both standalone commands are now versioned locally.**
The local branch includes [usage instructions](README.md), automated render
tests and CI configuration. The remote fork still lacks these changes.
Upstream licensing remains the main unresolved distribution question.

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
| [showcqt-encode](showcqt-encode) | Primary CLI | Both modes, URL cache, still/live video, previews, colour controls, stereo split, HD/UHD/square and portrait |

All three use Bash and FFmpeg with `showcqt`, `firequalizer`, libx264 and
AAC. The combined script also needs FFprobe, Python 3, GNU awk and standard
Unix utilities. URL downloads need yt-dlp. See [CLI help](showcqt-encode#L63-L140).
The combined low preset is not visually identical to the legacy one: at HD
it defaults to a 180 px sonogram and one transform per frame instead of three.

The [output guard](showcqt-encode#L278-L283) refuses existing outputs unless
`--overwrite` is explicit. `--print-cmd` skips the final encode, not URL preparation.

## Repairs and evidence

- Reconstructed the bar script's missing 89-line prefix using the matching
  Git version and February backup. The surviving tail was intact. Relative
  to Git, only the usage name, input selection and removal of `afifo` differ.
- Removed the unavailable `afifo` filter from both legacy graphs. All three
  scripts now select video from input 0 and audio from input 1, even when the
  background has its own soundtrack.
- Fixed the [stereo graph](showcqt-encode#L761-L782): each channel now feeds
  its own stereo pair instead of asking `amerge` for an unconnected input.
  Derived the mirror crop from the target height to avoid two extra portrait rows.
- Made individual flags override quality presets in either order, honoured
  low-mode `--count`, fixed `--test` option handling and added usage errors.
  Trimmed single-URL live backgrounds now seek with the audio. Progress uses
  the clip duration and handles FFmpeg's carriage returns.
- Made title lookup metadata-only, disabled playlist expansion and stopped
  failed yt-dlp calls before they could populate the cache.

**Verified on Linux with FFmpeg n9.1 and GNU awk 5.4.2:**

| Check | Result |
| --- | --- |
| Bash syntax for all three scripts and `git diff --check` for tracked edits | Passed |
| Both legacy scripts with a video background carrying audio | 0.15 s bounded FFmpeg runs passed using the null muxer |
| Combined low with cached live video, cached still, and bar with split hue | FFprobe confirmed 1920x1080, 1080x1080 and 1080x1920 respectively, H.264 at 24 fps and AAC, 0.5 s each |
| Missing arguments, unknown flag, bad resolution, preset overrides, simulated downloader failure | Expected errors or requested values |

Those initial MP4 checks used in-memory output. Follow-up tests wrote real MP4
files to temporary storage. [Five integration tests](test_render.py#L61-L148)
cover decoded tone frequency, short and silent backgrounds, mono input,
spectral placement, output guards and actual yt-dlp requests to a local server.
The [CI workflow](.github/workflows/render.yml) targets Ubuntu 24.04;
hosted CI has not run. No fresh third-party service downloads were needed.

Additional local checks:

- Portrait UHD preview: 2160x3840, 24 fps, 0.292 s video and 0.300 s audio.
- Three-minute synthetic track: square at 2 fps, audio and video both 180.000 s.
- Short frame checksum sequences matched before and after the plane mapping
  and graph refactor in all four paths (two combined, two standalone).
- Existing media, backups and local renders remain outside version control.

## Prioritised backlog

| Priority | Work | Done when |
| --- | --- | --- |
| P0 - complete | Version combined encoder and legacy fixes. | [Ignore rules](.gitignore) exclude local snapshots, video-ID downloads and default renders. |
| P1 - complete | Disambiguate [URL arguments](showcqt-encode#L258-L276) and protect outputs. | Explicit `--background`, `-o` and `--overwrite`; tests reject aliases and accidental replacement. |
| P1 - local pass | Run automated checks on another FFmpeg version. | Confirm the first hosted CI run before claiming compatibility with FFmpeg 6.1. |
| P1 - external | Obtain permission covering the original code and embedded PNGs. | [Provenance](README.md#provenance) recorded. No upstream licence found. No contact or licence grant assumed. |
| P2 - complete | Exercise short videos, missing streams, fresh downloads, interrupted cache entries and bypass. | [Cache publication](showcqt-encode#L398-L468) uses same-filesystem renames and stream checks. No unrelated fallback video. |
| P2 - complete | Check UHD, long tracks, unequal lengths, mono, custom ranges and invalid dimensions. | Validate before download. Use exact FFmpeg defaults and [hide misleading fixed labels](showcqt-encode#L720-L723) for custom ranges. |
| P3 - complete | Keep legacy commands standalone. Replace deprecated `mergeplanes` mapping and consolidate the primary graph. | Short reference checksums match. |

## What to try next

**1. Measure bass separation and transient response together.** At HD the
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
true resolving power. Test simultaneous notes one semitone apart, then
measure onset delay and decay with a gated tone before changing defaults.
Compare matched brightness, render time and peak separation. Keep analysis
settings independent of codec presets so a preview can predict the final look.

**2. Make custom ranges readable.** Generate ticks at logarithmic note
positions for the requested range and canvas width. Start with octave labels
and A4, then add denser markings only where they fit. Verify using the
[peak-position test](test_render.py#L85-L106). Retain the original artwork
for the standard range.

**3. Make previews cheaper to compare.** Add a single-frame contact sheet
at one timestamp comparing two or three analysis settings. Print effective
dimensions, frequency bins, source selection and estimated output duration
before an expensive render. Separate a network-free plan from `--print-cmd`,
whose temporary inputs currently expire after exit.

## Duplication relevant to maintenance

- The embedded PNG payloads are identical per mode: [legacy bar](showcqtbar-encode#L15-L57)
  and [combined bar](showcqt-encode#L551-L593), [legacy low](showcqtlow-encode#L15-L55)
  and [combined low](showcqt-encode#L596-L636). The two modes use different images.
- The equaliser blocks are identical in [bar](showcqtbar-encode#L59-L66),
  [low](showcqtlow-encode#L57-L64) and [combined](showcqt-encode#L648-L655).
- Both modes now use [one combined graph](showcqt-encode#L821-L847)
  with an optional mirror stack. Only the stack differs between the
  legacy [bar](showcqtbar-encode#L120-L141)
  and [low](showcqtlow-encode#L105-L125) graph assembly, not their CQT settings.
