"""Generate small visual assets at the final canvas resolution."""

import base64
import io
import math
from pathlib import Path
import sys

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    sys.exit("Generated axes and palettes require Python Pillow")


RATIOS = {
    "equal": [2 ** (n / 12) for n in range(12)],
    "just": [1, 16/15, 9/8, 6/5, 5/4, 4/3, 45/32, 3/2, 8/5, 5/3, 9/5, 15/8],
    "pythagorean": [1, 2187/2048, 9/8, 32/27, 81/64, 4/3, 729/512, 3/2,
                    6561/4096, 27/16, 16/9, 243/128],
}


def ticks(low, high, mode, a4, temperament):
    if mode == "hz":
        if high < 2 * low:
            step = 10 ** math.floor(math.log10((high - low) / 4))
            for n in range(math.ceil(low / step), math.floor(high / step) + 1):
                yield n * step, f"{n * step:g}", n % 5 == 0
            return
        for decade in range(1, 6):
            for n in range(1, 10):
                hz = n * 10 ** decade
                yield hz, f"{hz / 1000:g}k" if hz >= 1000 else str(hz), n in (1, 2, 5)
        return
    names = "A A# B C C# D D# E F F# G G#".split()
    for octave in range(math.floor(math.log2(low / a4)), math.ceil(math.log2(high / a4)) + 1):
        for i, ratio in enumerate(RATIOS[temperament]):
            label = names[i] + str(4 + octave + (i >= 3))
            yield a4 * 2 ** octave * ratio, label, i in (0, 3)


def axis(width, height, low, high, mode, a4, temperament):
    image = Image.new("LA", (width, height), (0, 70))
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype("DejaVuSansMono.ttf", max(10, int(height * 0.42)))
    note_spacing = width / (12 * math.log2(high / low))
    labels = []
    for hz, label, major in ticks(low, high, mode, a4, temperament):
        if not low <= hz <= high:
            continue
        x = round((width - 1) * math.log(hz / low) / math.log(high / low))
        draw.line((x, 0, x, height // (5 if major else 9)), (255, 255 if major else 130))
        if mode == "notes" and not major and note_spacing < draw.textlength("C#4", font=font) + 6:
            continue
        labels.append((not major, x, label))
    # Reserve space for A and C before fitting intervening labels.
    spans = []
    for minor, x, label in sorted(labels):
        radius = draw.textlength(label, font=font) / 2 + 3
        if x < radius or x + radius >= width or any(abs(x - p) < radius + r for p, r in spans):
            continue
        draw.text((x, height * 0.59), label, (255, 175 if minor else 255), font=font, anchor="mm")
        spans.append((x, radius))
    return image


def palette(width, colours):
    stops = [bytes.fromhex(hexcode) for hexcode in colours.split(",")]
    image = Image.new("RGB", (width, 1))
    for x in range(width):
        position = x * (len(stops) - 1) / (width - 1)
        a, b = stops[math.floor(position)], stops[math.ceil(position)]
        image.putpixel((x, 0), tuple(round(v + (w-v) * (position % 1)) for v, w in zip(a, b)))
    return image


def sheet(directory, time, output, overwrite):
    font = ImageFont.truetype("DejaVuSansMono.ttf", 18)
    for i, name in enumerate(("fast", "classic", "bass")):
        with Image.open(Path(directory) / (name + ".png")) as frame:
            frame.thumbnail((800, 960), Image.Resampling.LANCZOS)
            w, h = frame.size
            if not i:
                result = Image.new("RGB", (3*w + 4*12, h + 72), "#0e151a")
                draw = ImageDraw.Draw(result)
            x = 12 + i*(w + 12)
            result.paste(frame, (x, 52))
            draw.text((x, 15), f"0{i+1}  /  {name.upper()}", "#7dffcb", font=font)
            draw.text((x+w, 15), time + " s", "#d3e0e7", font=font, anchor="ra")
    with open(output, "wb" if overwrite == "-y" else "xb") as target:
        result.save(target, "PNG")


if __name__ == "__main__":
    if sys.argv[1] == "sheet":
        sheet(*sys.argv[2:])
    elif sys.argv[1] == "palette":
        _, _, w, stops, destination = sys.argv
        palette(int(w), stops).save(destination)
    else:
        _, _, w, h, lo, hi, mode, reference, scale = sys.argv
        png = io.BytesIO()
        axis(int(w), int(h), float(lo), float(hi), mode, float(reference), scale).save(png, "PNG")
        print("image/png;base64," + base64.b64encode(png.getvalue()).decode("ascii"))
