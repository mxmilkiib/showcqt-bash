"""Noncommercial demonstration using a credited excerpt of Toucan Music TOU355."""

import argparse
import math
from pathlib import Path
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFont


HERE = Path(__file__).resolve().parent
ENCODER = HERE.parent / "showcqt-encode"
TRACK = "https://archive.org/download/tou355/the_elbow_shuffle.mp3"
START = 70
LENGTH = 12
POSTER_TIME = 8


def artwork(path):
    ink, paper, mint, coral = "#07161E", "#F3F4DB", "#6BFFD3", "#FF714E"
    image = Image.new("RGB", (1920, 1080), ink)
    draw = ImageDraw.Draw(image)

    def text(x, y, label, size, fill, face="DejaVuSansMono", anchor="lt"):
        font = ImageFont.truetype(face + ".ttf", size)
        draw.text((x, y), label, font=font, fill=fill, anchor=anchor)

    # A family of eccentric grooves breaks into two arcs around the spectrum.
    for i in range(66):
        r = 90 + i * 8
        x = 1600 + 36 * math.sin(i / 9)
        y = 54 + 7 * i
        draw.ellipse((x-r, y-r, x+r, y+r), outline="#14303A", width=2)
    for i in range(1, 32):
        x = i * 60
        draw.line((x, 316, x, 764), fill="#102830")
    for y in (316, 391, 466, 614, 689, 764):
        draw.line((0, y, 1920, y), fill="#173039")
    for i in range(6):
        x = 75 + i * 23
        draw.polygon([(x, 94), (x+18, 57), (x+32, 57), (x+14, 94)], fill=coral)
    text(252, 66, "TOUCAN MUSIC   /   TOU355    +    SPEED GARAGE", 22, mint)
    text(70, 135, "THE ELBOW SHUFFLE", 104, paper, "DejaVuSans-Bold")
    text(79, 246, "DIAMOND CUTS", 38, coral, "DejaVuSans-Bold")
    text(1840, 64, "01:10 - 01:22", 25, paper, anchor="rt")
    text(1840, 106, "2019   /   UK", 22, mint, anchor="rt")
    for y, channel in [(483, "L"), (578, "R")]:
        text(20, y, channel, 20, mint)
    text(76, 868, "24 Hz   /   8 OCTAVES   /   6144 Hz", 23, mint)
    text(1840, 865, "SHOWCQT    /    BASS    +    L/R", 23, paper, anchor="rt")
    draw.line((76, 928, 1844, 928), fill="#375059", width=2)
    text(76, 965, "MUSIC EXCERPT + VISUALISATION    /    CC BY-NC 4.0", 20, paper)
    text(76, 1003, "creativecommons.org/licenses/by-nc/4.0/", 19, "#9FB9C0")
    text(1840, 1003, "toucanmusic.com/releases/tou355", 19, "#9FB9C0", anchor="rt")
    image.save(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--benchmark", action="store_true", help="measure two seconds instead")
    args = parser.parse_args()
    video = HERE / "the-elbow-shuffle.mp4"
    sheet = HERE / "the-elbow-shuffle-sheet.png"
    poster = HERE / "the-elbow-shuffle.png"
    if not args.benchmark and any(p.exists() for p in (video, sheet, poster)):
        parser.error("Example outputs already exist; move them first to keep them safe.")
    with tempfile.TemporaryDirectory() as work:
        cover = Path(work) / "sleeve.png"
        artwork(cover)
        common = [ENCODER, "--profile", "garage", "--crf", "19", "--background", cover]
        clip = ["--trim-start", str(START), "--trim-len", str(LENGTH)]
        if args.benchmark:
            subprocess.run([*common, "--benchmark", *clip, TRACK, video], check=True)
            return
        subprocess.run([*common, "--sheet", str(START + POSTER_TIME), TRACK, sheet], check=True)
        subprocess.run([*common, *clip, TRACK, video], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-n", "-ss", str(POSTER_TIME), "-i", video,
                        "-frames:v", "1", "-update", "1", poster], check=True)


if __name__ == "__main__":
    main()
