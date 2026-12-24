"""Measure rendered CQT response with deterministic synthetic audio."""

import argparse
import json
import math
from pathlib import Path
import subprocess
import tempfile


ENCODER = Path(__file__).resolve().with_name("showcqt-encode")
FPS = 30
WIDTH = 1920


def column(hz):
    return round(192 * math.log2(hz / 20.015231264080075) - 0.5)


def signals():
    # One single-tone reference, one semitone pair and an A major triad.
    for name, notes in [("bass", [55]), ("pair", [55, 55 * 2 ** (1/12)]),
                        ("chord", [220, 277.183, 329.628])]:
        yield name, "+".join(f"0.12*sin(2*PI*{f}*t)" for f in notes), notes
    yield "gate", "0.15*sin(2*PI*440*t)*between(t,0.4,0.8)", []
    yield "impulse", "eq(n,24000)", []
    # Linear chirp: instantaneous frequency 110 + 880*t Hz.
    yield "sweep", "0.15*sin(2*PI*(110*t+440*t*t))", []


def measure(work, analysis, name, notes):
    video = f"{analysis}-{name}.mp4"
    # A single sample has little energy in each bin. Lift it above codec quantisation.
    gain = ["--bar-gain", "6", "--sono-gain", "7"] if name == "impulse" else []
    subprocess.run([ENCODER, "--bar", "--quality", "preview", "--analysis", analysis,
                    "--fps", str(FPS), "--axis", "off", *gain, "black.png", name + ".wav", video],
                   cwd=work, check=True, stdout=subprocess.DEVNULL)
    strip = "2:0:514" if name == "impulse" else "16:0:498"
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", video, "-vf",
                                   f"crop=1920:{strip},format=gray,scale=1920:1:flags=area",
                                   "-f", "rawvideo", "-"], cwd=work)
    frames = [raw[i:i+WIDTH] for i in range(0, len(raw), WIDTH)]
    if notes:
        row = frames[18]
        result = {"level_at_notes": [row[column(f)] for f in notes]}
        if name == "bass":
            result["width_90pct_px"] = sum(v >= max(row) * 0.9 for v in row) if max(row) else None
        if name == "pair":
            a, b = map(column, notes)
            level = min(row[a], row[b])
            result["valley_depth"] = round(1 - min(row[a:b+1]) / level, 3) if level else None
        return result
    if name == "sweep":
        errors = [abs(row.index(max(row)) - column(110 + 880*i/FPS))
                  for i, row in enumerate(frames) if 6 <= i < 30]
        return {"mean_peak_error_px": round(sum(errors) / len(errors), 2)}
    levels = [max(row) for row in frames]
    active = [i for i, v in enumerate(levels) if v and v >= max(levels) * 0.25]
    start, end = (0.4, 0.8) if name == "gate" else (0.5, 0.5)
    return {"peak": max(levels),
            "onset_offset_ms": round(1000 * (active[0]/FPS - start)) if active else None,
            "tail_ms": round(1000 * ((active[-1]+1)/FPS - end)) if active else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("presets", nargs="*", default=["classic", "bass"])
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black",
                        "-frames:v", "1", "-threads", "1", "black.png"], cwd=work, check=True)
        results = {}
        for name, expression, notes in signals():
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            f"aevalsrc='{expression}':s=48000:d=1.2", name + ".wav"],
                           cwd=work, check=True)
            for preset in dict.fromkeys(args.presets):
                results.setdefault(preset, {})[name] = measure(work, preset, name, notes)
        print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
