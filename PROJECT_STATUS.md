# showcqt-bash project status - 2026-12-24

**Short local renders work. A fresh clone does not contain the combined encoder
or the FFmpeg fixes.** The first priority is to preserve the local work in
version control without including downloaded media, renders or backups.

## Upstream check

Local `master`, [the fork](https://github.com/mxmilkiib/showcqt-bash) and
[the original project](https://github.com/mfcc64/showcqt-bash) share the same
[single commit](https://github.com/mfcc64/showcqt-bash/commit/028ea392fec52cce22dee8aceab50c5039255e28).
Both GitHub repositories reported a last push on 2018-12-27, only `master`,
no tags and no open issues or pull requests. There is nothing to merge.
GitHub lists no licence for the parent. No explicit TODO or FIXME entries
turned up in the active scripts. The backlog below comes from this assessment.

## What runs

| Entry point | Working tree | Purpose |
| --- | --- | --- |
| [showcqtbar-encode](showcqtbar-encode) | Tracked, modified | Reflected bars, 1080p60, image and audio arguments |
| [showcqtlow-encode](showcqtlow-encode) | Tracked, modified | Bars plus a 120 px sonogram, 1080p60 |
| [showcqt-encode](showcqt-encode) | Untracked | Both modes, URL cache, still/live video, previews, colour controls, stereo split, HD/UHD/square and portrait |

All three use Bash and FFmpeg with `showcqt`, `firequalizer`, libx264 and
AAC. The combined script also needs FFprobe, Python 3, GNU awk and standard
Unix utilities. URL downloads need yt-dlp. See [CLI help](showcqt-encode#L65-L138).
The combined low preset is not visually identical to the legacy one: at HD
it defaults to a 180 px sonogram and one transform per frame instead of three.

**Use a new output name.** The [combined encode command](showcqt-encode#L862-L877)
passes `-y`. `--print-cmd` skips the final encode, not URL preparation.

## Repairs and evidence

- Reconstructed the bar script's missing 89-line prefix using the matching
  Git version and February backup. The surviving tail was intact. Relative
  to Git, only the usage name, input selection and removal of `afifo` differ.
- Removed the unavailable `afifo` filter from both legacy graphs. All three
  scripts now select video from input 0 and audio from input 1, even when the
  background has its own soundtrack.
- Fixed the [stereo graph](showcqt-encode#L713-L734): each channel now feeds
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

The MP4 checks used in-memory output with an explicit MP4 muxer. Cached tests
exercised frame selection and fallback, not fresh network downloads. No
full-track, UHD, visual fidelity, cross-version or performance checks yet.
There is no committed test suite or CI.

## Prioritised backlog

| Priority | Work | Done when |
| --- | --- | --- |
| P0 - preserve | Review and version the combined script, legacy fixes and this report separately from local artifacts. Add narrow ignore rules for backups and generated renders. | A clean checkout contains all three executables and no personal media or backups. |
| P1 - output safety | Resolve [URL plus existing path ambiguity](showcqt-encode#L252-L266) with explicit input/output options. Replace silent overwrite with an explicit choice. | Repeating a command cannot switch the audio source or overwrite a file without consent. |
| P1 - regression checks | Automate short offline renders with synthetic tones, a still and a background with different audio. Check frequency, duration, dimensions and exit codes. | CI catches wrong-track selection, broken filters, bad crops and stereo failures without downloads. |
| P1 - distribution | Clarify permission for upstream scripts and embedded PNGs before redistribution. Document installation and local/URL examples in a README. | Provenance, terms and minimum supported tool versions are clear. |
| P2 - URL handling | Test fresh downloads, `--no-cache`, interrupted cache writes, short videos and missing streams. Make the fallback video for `--yt-bg` explicit. | No unexpected downloads, partial cache hits or silent empty renders. |
| P2 - rendering | Check UHD, long tracks, unequal background/audio lengths, mono, and custom frequency ranges against the fixed note labels. Validate numeric options and `--sono-h` bounds before downloading. | Labels, timing and geometry match the selected settings or fail with a useful message. |
| P3 - maintenance | Decide whether the legacy commands must remain standalone. Replace deprecated `mergeplanes` mapping after establishing an FFmpeg baseline. | Preserve legacy defaults and compare reference frames before sharing code. |

## Duplication relevant to maintenance

- The embedded PNG payloads are identical per mode: [legacy bar](showcqtbar-encode#L15-L57)
  and [combined bar](showcqt-encode#L505-L547), [legacy low](showcqtlow-encode#L15-L55)
  and [combined low](showcqt-encode#L550-L590). The two modes use different images.
- The equaliser blocks are identical in [bar](showcqtbar-encode#L59-L66),
  [low](showcqtlow-encode#L57-L64) and [combined](showcqt-encode#L602-L609).
- The combined [bar graph](showcqt-encode#L780-L801) and
  [low graph](showcqt-encode#L803-L823) differ only by the mirror stack.
  The same distinction applies to the legacy [bar](showcqtbar-encode#L120-L141)
  and [low](showcqtlow-encode#L105-L125) graph assembly, not their CQT settings.
