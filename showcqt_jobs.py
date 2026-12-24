"""Local workflow helpers for the Bash encoder."""

import csv
from pathlib import Path
import subprocess
import sys


ENCODER = Path(__file__).resolve().with_name("showcqt-encode")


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


if __name__ == "__main__":
    batch(sys.argv[2], sys.argv[3:])
