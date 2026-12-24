"""Noncommercial demonstration using a credited excerpt of Toucan Music TOU355."""

import argparse
import math
from pathlib import Path
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFont
from PIL.PngImagePlugin import PngInfo


HERE = Path(__file__).resolve().parent
ENCODER = HERE.parent / "showcqt-encode"
TRACK = "https://archive.org/download/tou355/the_elbow_shuffle.mp3"
START = 70
LENGTH = 12
POSTER_TIME = 8
CREDIT = ("Diamond Cuts - The Elbow Shuffle, Toucan Music TOU355 (2019). "
          "Excerpt 01:10-01:22 with original visualisation. "
          "https://www.toucanmusic.com/releases/tou355 | "
          "CC BY-NC 4.0 https://creativecommons.org/licenses/by-nc/4.0/")


def grooves(draw):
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
        draw.polygon([(x, 94), (x+18, 57), (x+32, 57), (x+14, 94)], fill="#FF714E")


def artwork(path, style, titles):
    image = Image.new("RGB", (1920, 1080), "#07161E" if style == "garage" else "#030508")
    draw = ImageDraw.Draw(image)
    if style == "garage":
        grooves(draw)
    if titles:
        y = 130 if style == "garage" else 48
        draw.text((64, y), "THE ELBOW SHUFFLE", "#F3F4DB",
                  font=ImageFont.truetype("DejaVuSans-Bold.ttf", 56), anchor="lt")
        draw.text((66, y + 68), "DIAMOND CUTS", "#FF944F",
                  font=ImageFont.truetype("DejaVuSansMono.ttf", 28), anchor="lt")
    image.save(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--style", choices=("waterfall", "waterfall-detail", "phosphor", "garage"),
                        default="waterfall")
    parser.add_argument("--titles", action="store_true", help="show track title and artist")
    parser.add_argument("--benchmark", action="store_true", help="measure two seconds instead")
    args = parser.parse_args()
    stem = f"the-elbow-shuffle-{args.style}" + ("-titles" if args.titles else "")
    video = HERE / f"{stem}.mp4"
    sheet = HERE / f"{stem}-sheet.png"
    poster = HERE / f"{stem}.png"
    if not args.benchmark and any(p.exists() for p in (video, sheet, poster)):
        parser.error("Example outputs already exist; move them first to keep them safe.")
    with tempfile.TemporaryDirectory() as work:
        cover = Path(work) / "sleeve.png"
        artwork(cover, args.style, args.titles)
        common = [ENCODER, "--profile", args.style, "--crf", "19", "--background", cover]
        clip = ["--trim-start", str(START), "--trim-len", str(LENGTH)]
        if args.benchmark:
            subprocess.run([*common, "--benchmark", *clip, TRACK, video], check=True)
            return
        work = Path(work)
        subprocess.run([*common, "--sheet", str(START + POSTER_TIME), TRACK, work / "sheet.png"], check=True)
        subprocess.run([*common, *clip, TRACK, work / "clip.mp4"], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-n", "-i", work / "clip.mp4", "-c", "copy",
                        "-metadata", "title=The Elbow Shuffle", "-metadata", "artist=Diamond Cuts",
                        "-metadata", f"comment={CREDIT}", "-movflags", "+faststart", video], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-n", "-ss", str(POSTER_TIME), "-i", video,
                        "-frames:v", "1", "-update", "1", work / "poster.png"], check=True)
        info = PngInfo()
        info.add_text("Description", CREDIT)
        for source, output in [("poster.png", poster), ("sheet.png", sheet)]:
            with Image.open(work / source) as image, output.open("xb") as target:
                image.save(target, "PNG", pnginfo=info)


if __name__ == "__main__":
    main()
