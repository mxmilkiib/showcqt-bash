"""Local workflow helpers for the Bash encoder."""

import csv
import json
import os
from pathlib import Path
import re
import subprocess
import sys


ENCODER = Path(__file__).resolve().with_name("showcqt-encode")
ROOT = Path(__file__).resolve().parent

VALUE_FLAGS = {
    "--contour", "--fill", "--bloom", "--phosphor", "--stereo-boost",
    "--left-color", "--mid-color", "--right-color", "--peaks", "--peak-range",
    "--peak-color", "--note-release", "--history", "--fade", "--transients",
    "--compression", "--tilt", "--render-scale", "--background", "-o", "--output",
    "--res", "--contrast", "--blur-bg", "--bg-opacity", "--hue", "--left-hue",
    "--right-hue", "--stereo", "--palette", "--weighting", "--decay",
    "--persistence", "--depth", "--audio", "--crf", "--preset", "--fps",
    "--frame-time", "--sono-h", "--bar-gain", "--sono-gain", "--count",
    "--fcount", "--tc", "--analysis", "--window", "--attack", "--axis", "--a4",
    "--temperament", "--basefreq", "--endfreq", "--quality", "--sheet",
    "--trim-start", "--trim-len", "--profile",
}
PLAYLIST_REJECTED = {
    "--batch", "--playlist", "--output", "-o", "--overwrite", "--test", "--sheet",
    "--estimate", "--preview", "--benchmark", "--print-cmd", "--help", "-h",
}


def batch(manifest, flags):
    if any(flag in flags for flag in ("--batch", "--background", "--output", "-o", "--test", "--overwrite")):
        sys.exit("Batch jobs specify their own inputs and never overwrite outputs")
    jobs = []
    outputs = set()
    with open(manifest, encoding="utf-8", newline="") as source:
        for line, row in enumerate(csv.reader(source, delimiter="\t"), 1):
            if not row or row[0].startswith("#"):
                continue
            if len(row) != 3 or not all(row):
                sys.exit(f"{manifest}:{line}: expected background, audio and output separated by tabs")
            background, audio, output = row
            destination = Path(output).resolve()
            if destination in outputs or (destination.exists() and "--dry-run" not in flags):
                sys.exit(f"{manifest}:{line}: duplicate or existing output: {output}")
            outputs.add(destination)
            jobs.append([ENCODER, *flags, "--background", background, "--", audio, output])
    if not jobs:
        sys.exit("Batch contains no jobs")
    for index, command in enumerate(jobs, 1):
        print(f"[{index}/{len(jobs)}] {command[-1]}", file=sys.stderr)
        result = subprocess.run(command)
        if result.returncode:
            sys.exit(result.returncode)


def positional_arguments(flags):
    positional = []
    index = 0
    while index < len(flags):
        flag = flags[index]
        if flag == "--":
            positional.extend(flags[index + 1:])
            break
        if flag in VALUE_FLAGS:
            index += 2
        elif flag.startswith("-"):
            index += 1
        else:
            positional.append(flag)
            index += 1
    return positional


def profile_expanded_flags(flags):
    if "--profile" in flags[1:]:
        sys.exit("In playlist mode, --profile must be the first render flag")
    if not flags or flags[0] != "--profile":
        return flags
    if len(flags) < 2 or not re.fullmatch(r"[a-zA-Z0-9_-]+", flags[1]):
        sys.exit("Expected a profile name")
    config = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "showcqt-encode" / f"{flags[1]}.conf"
    profile = config if config.is_file() else ROOT / "profiles" / f"{flags[1]}.conf"
    if not profile.is_file():
        sys.exit(f"Unknown profile: {flags[1]}")
    expanded = []
    for number, line in enumerate(profile.read_text(encoding="utf-8").splitlines(), 1):
        words = line.split()
        if not words or words[0].startswith("#"):
            continue
        if len(words) > 2 or not words[0].startswith("--"):
            sys.exit(f"Expected one option per line in {profile}:{number}")
        expanded.extend(words)
    return expanded + flags[2:]


def output_extension(flags):
    expanded = profile_expanded_flags(flags)
    codec = ""
    for index, flag in enumerate(expanded[:-1]):
        if flag == "--audio":
            codec = expanded[index + 1]
    if "--archive" in expanded or codec == "flac":
        return "mkv"
    return "mp4"


def safe_component(title):
    return re.sub(r"[^A-Za-z0-9._-]", "_", title) or "track"


def playlist_entries(url, item_spec):
    template = "\t".join((
        "%(playlist_index)j", "%(id)j", "%(title)j", "%(url)j", "%(ie_key)j", "%(playlist_title)j",
    ))
    command = ["yt-dlp", "--flat-playlist", "--yes-playlist", "--ignore-errors"]
    if item_spec:
        command += ["-I", item_spec]
    command += ["--print", template, url]
    try:
        result = subprocess.run(command, capture_output=True, text=True)
    except FileNotFoundError:
        sys.exit("Error: 'yt-dlp' is required but not found in PATH.")
    if result.returncode:
        detail = result.stderr.strip().splitlines()[-1] if result.stderr.strip() else "unknown yt-dlp error"
        sys.exit(f"Could not expand playlist: {detail}")
    items = []
    skipped = 0
    playlist_title = ""
    for position, line in enumerate(result.stdout.splitlines(), 1):
        fields = line.split("\t")
        if len(fields) != 6:
            skipped += 1
            continue
        try:
            index, video_id, title, item_url, ie_key, list_title = map(json.loads, fields)
        except json.JSONDecodeError:
            skipped += 1
            continue
        if isinstance(list_title, str) and list_title:
            playlist_title = playlist_title or list_title
        if ie_key == "Youtube" and video_id:
            item_url = f"https://www.youtube.com/watch?v={video_id}"
        if not isinstance(item_url, str) or not item_url.startswith(("http://", "https://")):
            skipped += 1
            continue
        if not isinstance(index, int) or index < 1:
            index = position
        title = title or video_id or f"track-{index}"
        items.append({"index": index, "title": str(title), "url": item_url})
    if not items:
        sys.exit("Playlist metadata contained no downloadable entries")
    return playlist_title or url, items, skipped


def playlist(url, flags):
    output_dir = Path.cwd()
    item_spec = ""
    render_flags = []
    index = 0
    while index < len(flags):
        if flags[index] in ("--output-dir", "--playlist-items"):
            if index + 1 >= len(flags) or flags[index + 1].startswith("--"):
                sys.exit(f"missing value for {flags[index]}")
            if flags[index] == "--output-dir":
                output_dir = Path(flags[index + 1]).expanduser()
            else:
                item_spec = flags[index + 1]
            index += 2
        else:
            render_flags.append(flags[index])
            index += 1
    rejected = sorted(set(render_flags) & PLAYLIST_REJECTED)
    if rejected:
        sys.exit(f"Not a playlist render setting: {rejected[0]}")
    positional = positional_arguments(render_flags)
    if positional:
        sys.exit("Playlist mode does not take positional inputs or outputs; use --output-dir DIR")
    if output_dir.exists() and not output_dir.is_dir():
        sys.exit(f"Playlist output path is not a directory: {output_dir}")
    output_dir = output_dir.resolve()
    title, items, skipped = playlist_entries(url, item_spec)
    extension = output_extension(render_flags)
    width = max(3, len(str(max(item["index"] for item in items))))
    jobs = []
    for item in items:
        filename = f"{item['index']:0{width}d}_{safe_component(item['title'])}.{extension}"
        output = output_dir / filename
        jobs.append((item, output, [ENCODER, *render_flags, "--", item["url"], str(output)]))
    plural = "" if len(jobs) == 1 else "s"
    print(f"Playlist: {title} ({len(jobs)} video{plural})", file=sys.stderr)
    if skipped:
        print(f"Skipped {skipped} playlist entr{'y' if skipped == 1 else 'ies'} without a downloadable URL", file=sys.stderr)
    if "--dry-run" not in render_flags:
        output_dir.mkdir(parents=True, exist_ok=True)
        first = jobs[0]
        preflight = subprocess.run(
            [ENCODER, *render_flags, "--dry-run", "--", first[0]["url"], str(first[1])],
            capture_output=True)
        if preflight.returncode:
            sys.stderr.buffer.write(preflight.stdout + preflight.stderr)
            sys.exit("Playlist render flags failed validation")
    failures = []
    for number, (item, output, command) in enumerate(jobs, 1):
        print(f"[{number}/{len(jobs)}] {output.name}", file=sys.stderr)
        result = subprocess.run(command)
        if result.returncode:
            failures.append((item, output, result.returncode))
            print(f"Failed: {item['title']} (exit {result.returncode})", file=sys.stderr)
    if failures:
        print(f"Playlist finished with {len(failures)} failed item(s):", file=sys.stderr)
        for item, output, status in failures:
            print(f"  {output.name}: exit {status}", file=sys.stderr)
        sys.exit(1)


def main():
    if len(sys.argv) < 3:
        sys.exit("Expected a workflow and its input")
    if sys.argv[1] == "batch":
        batch(sys.argv[2], sys.argv[3:])
    elif sys.argv[1] == "playlist":
        playlist(sys.argv[2], sys.argv[3:])
    else:
        sys.exit(f"Unknown workflow: {sys.argv[1]}")


if __name__ == "__main__":
    main()
