"""Optional waterfall renderer. FFmpeg supplies short strips of stereo CQT data."""

import argparse
import base64
from fractions import Fraction
import io
import math
import subprocess
import sys

try:
    import numpy as np
    from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
except ImportError:
    sys.exit("Waterfall effects require Python NumPy and Pillow")

from showcqt_art import ticks


def bounded(low, high):
    def parse(text):
        value = float(text)
        if not low <= value <= high:
            raise argparse.ArgumentTypeError(f"expected {low} to {high}")
        return value
    return parse


def rgb(text):
    if len(text) != 6:
        raise argparse.ArgumentTypeError("expected RRGGBB")
    try:
        value = bytes.fromhex(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected RRGGBB") from exc
    return np.array(tuple(value), dtype=np.float32) / 255


def options():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for option in ("contour", "bloom", "fade", "transients", "peaks"):
        parser.add_argument("--" + option, type=bounded(0, 1), default=0)
    parser.add_argument("--fill", type=bounded(0, 1), default=1)
    parser.add_argument("--phosphor", type=bounded(0, 3), default=0)
    parser.add_argument("--stereo-boost", type=bounded(0, 5), default=1)
    parser.add_argument("--compression", type=bounded(0, 1000), default=0)
    parser.add_argument("--tilt", type=bounded(-6, 6), default=0)
    parser.add_argument("--peak-range", type=bounded(0, 120), default=72)
    parser.add_argument("--render-scale", type=bounded(30, 100), default=100)
    for option in ("left-color", "mid-color", "right-color", "peak-color"):
        parser.add_argument("--" + option, type=rgb)
    parser.add_argument("--history", type=bounded(0.1, 60))
    parser.add_argument("--note-release", type=bounded(0, 5))
    for flag in ("phase", "reactive-notes", "octaves", "fundamental", "check"):
        parser.add_argument("--" + flag, action="store_true")
    parser.add_argument("--geometry", nargs=4, type=int, required=True)
    parser.add_argument("--scale", nargs=3, type=float, required=True)
    parser.add_argument("--temperament", required=True)
    parser.add_argument("--gamma", nargs=2, type=float, required=True)
    parser.add_argument("--fps", type=Fraction, required=True)
    parser.add_argument("--count", type=int, required=True)
    parser.add_argument("--axis-data")
    parser.add_argument("--analysis-filter")
    parser.add_argument("--source")
    parser.add_argument("--start")
    parser.add_argument("--length")
    parser.add_argument("encoder", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.geometry[3] == 0:
        parser.error("waterfall effects require a nonzero sonogram height")
    if args.note_release is not None or args.octaves:
        args.reactive_notes = True
    if args.note_release is None:
        args.note_release = 0.2
    return args


def stereo_colour(levels, boost, mid_side=None, endpoints=None):
    """Keep common energy neutral. Equal mid/side power means no phase cue."""
    if endpoints is None:
        endpoints = (np.array([1, 0.58, 0], dtype=np.float32),
                     np.ones(3, dtype=np.float32),
                     np.array([0, 0.42, 1], dtype=np.float32))
    left_colour, mid_colour, right_colour = endpoints
    left, right = levels[..., 0], levels[..., 1]
    peak = np.maximum(left, right)
    red = np.maximum(0, peak - boost * (peak - left))
    blue = np.maximum(0, peak - boost * (peak - right))
    common = np.minimum(red, blue)
    colour = (common[..., None] * mid_colour +
              (red - common)[..., None] * left_colour +
              (blue - common)[..., None] * right_colour)
    if mid_side is not None:
        mid, side = mid_side[..., 0] ** 2, mid_side[..., 1] ** 2
        polarity = (side - mid) / (side + mid + 1e-10)
        amount = np.clip((polarity - 0.6) / 0.4, 0, 1)[..., None]
        colour += amount * (peak[..., None] * np.array([1, 0.18, 0.85]) - colour)
    return colour


class History:
    """A duplicated ring keeps the visible slice contiguous across wraparound."""

    def __init__(self, rows, width, rate, seconds, fade):
        self.rows = rows
        self.buffer = np.zeros((rows * 2, width, 3), dtype=np.uint8)
        self.step = rows / (rate * seconds) if seconds else 1
        self.fade = np.linspace(1, 1 - fade, rows, dtype=np.float32)[:, None, None] if fade else None
        self.sample = 0
        self.head = 0

    def push(self, line):
        distance = int(self.sample * self.step) - int((self.sample - 1) * self.step)
        self.sample += 1
        if distance == 0:
            # Pool rather than discard transients when many transforms share a row.
            line = np.maximum(line, self.buffer[self.head])
        for _ in range(max(1, min(distance, self.rows))):
            if distance:
                self.head = (self.head - 1) % self.rows
            self.buffer[self.head] = self.buffer[self.head + self.rows] = line

    def image(self):
        view = self.buffer[self.head:self.head + self.rows]
        if self.fade is None:
            return view
        return (view * self.fade).astype(np.uint8)


class Renderer:
    def __init__(self, args):
        self.args = args
        w, h, axis_h, rows = args.geometry
        self.top = h - axis_h - rows
        self.frame = np.empty((h, w, 3), dtype=np.uint8)
        history = args.history
        if history is None:
            # Pool rows at reduced internal resolutions so the upscaled
            # waterfall keeps the same visual speed.
            history = rows / (float(args.fps) * args.count) * 100 / args.render_scale
        self.history = History(rows, w, float(args.fps) * args.count, history, args.fade)
        self.previous = np.zeros(w, dtype=np.float32)
        self.trail = None
        low, high, reference = args.scale
        self.frequency = low * (high / low) ** ((np.arange(w) + 0.5) / w)
        self.tilt = (10 ** (args.tilt * np.log2(self.frequency / 440) / 20)).astype(np.float32)
        self.log_step = math.log(high / low) / w
        self.endpoints = tuple(value if value is not None else default for value, default in (
            (args.left_color, np.array([1, 0.58, 0], dtype=np.float32)),
            (args.mid_color, np.ones(3, dtype=np.float32)),
            (args.right_color, np.array([0, 0.42, 1], dtype=np.float32))))
        self.peak_colour = args.peak_color if args.peak_color is not None else np.ones(3, dtype=np.float32)
        span = 12 * math.log2(high / low)
        bins = int(round(w * min(args.peak_range, span) / span))
        positions = np.arange(max(0, bins), dtype=np.float32)
        self.peak_weight = np.cos(0.5 * math.pi * positions / max(1, bins)) ** 2
        self.font = ImageFont.truetype("DejaVuSansMono.ttf", max(12, axis_h // 2)) if args.fundamental else None
        self.axis = None
        if args.axis_data:
            png = base64.b64decode(args.axis_data.split(",", 1)[1])
            art = Image.open(io.BytesIO(png)).convert("LA").resize((w, axis_h))
            self.axis = np.asarray(art, dtype=np.float32) / 255
        notes = ticks(low / 2, high * 2, "notes", reference, args.temperament)
        self.notes = np.array([hz for hz, _, _ in notes])
        self.key = np.searchsorted(np.sqrt(self.notes[:-1] * self.notes[1:]), self.frequency)
        self.held = np.zeros(len(self.notes), dtype=np.float32)

    def tint_peaks(self, colour, amplitude):
        # Emphasise genuine local maxima, fading the tint out across peak-range.
        if not self.peak_weight.size:
            return
        limit = len(self.peak_weight)
        peak_colour = self.peak_colour
        kernel = np.array([1, 4, 6, 4, 1], dtype=np.float32) / 16
        for row in range(amplitude.shape[0]):
            part = amplitude[row, :limit]
            threshold = max(0.005, part.max(initial=0) * 0.18)
            smooth = np.convolve(part, kernel, mode="same")
            peaks = np.flatnonzero((smooth[1:-1] > smooth[:-2]) &
                                   (smooth[1:-1] >= smooth[2:]) &
                                   (part[1:-1] > threshold)) + 1
            if not peaks.size:
                continue
            width = amplitude.shape[1]
            half = max(1, round(width / 1920))
            amount_map = np.zeros(limit, dtype=np.float32)
            centre_amount = self.args.peaks * self.peak_weight[peaks]
            for offset in range(-half, half + 1):
                valid = (peaks + offset >= 0) & (peaks + offset < limit)
                indices = peaks[valid] + offset
                amount = centre_amount[valid] * (1 - abs(offset) / (half + 1))
                np.maximum.at(amount_map, indices, amount)
            marked = np.flatnonzero(amount_map)
            amount = amount_map[marked, None]
            level = colour[row, marked].max(axis=1, keepdims=True)
            colour[row, marked] = (colour[row, marked] * (1 - amount) +
                                   level * peak_colour * amount)

    def analyse(self, strip):
        # FFmpeg sends fourth-root power through 8-bit channels. Unity gain
        # avoids the clipped plateaus caused by the stock 19x display gain.
        amplitude = (strip[..., ::2].astype(np.float32) / 255) ** 2
        left_right = amplitude[:self.args.count] * self.tilt[None, :, None]
        mid_side = amplitude[self.args.count:] if self.args.phase else None
        powers = np.mean(left_right ** 2, axis=2)
        power = powers[0]
        height = np.minimum(1, (1.7 ** 2 * power) ** (1 / self.args.gamma[0]))
        k = self.args.compression
        if k:
            intensity = np.log1p(k * np.minimum(left_right, 1)) / math.log1p(k)
        else:
            intensity = np.minimum(1, left_right * 19)
        levels = intensity ** (2 / self.args.gamma[1])
        colour = stereo_colour(levels, self.args.stereo_boost, mid_side, self.endpoints)
        if self.args.peaks:
            self.tint_peaks(colour, np.sqrt(powers))
        return height, colour, np.sqrt(power)

    def draw_top(self, height, colour):
        args = self.args
        w, _, _, _ = args.geometry
        peaks = np.rint((self.top - 1) * height).astype(np.int32)
        top = self.frame[:self.top]
        top.fill(0)
        size = int(peaks.max()) + 1
        y = np.arange(size - 1, -1, -1, dtype=np.float32)[:, None]
        relative = y / np.maximum(peaks, 1)
        fill = np.clip(2 * (1 - relative), 0, 1)
        fill *= args.fill * (args.fill + (1 - args.fill) * np.minimum(1, relative))
        if args.contour:
            # A one-pixel contour follows connected peaks, not the baseline.
            mask = Image.new("L", (w, self.top))
            trace = ImageDraw.Draw(mask)
            trace.line(list(enumerate((self.top - 1 - peaks).tolist())), 255, max(1, w // 960))
            edge = np.asarray(mask)[-size:].astype(np.float32) / 255
            fill += edge * args.contour * 1.6
        top[-size:] = np.minimum(255, fill[:, :, None] * (colour * 255))
        if not args.bloom and not args.phosphor:
            return
        image = Image.fromarray(top)
        if args.bloom:
            glow = image.resize((w // 4, max(1, self.top // 4)), Image.Resampling.BOX)
            glow = glow.filter(ImageFilter.GaussianBlur(max(1, w / 720))).resize(image.size)
            image = ImageChops.screen(image, glow.point(lambda x: x * args.bloom))
        if args.phosphor:
            if self.trail is not None:
                decay = 0.5 ** (1 / (float(args.fps) * args.phosphor))
                image = ImageChops.lighter(image, self.trail.point(lambda x: int(x * decay)))
            self.trail = image
        top[:] = image

    def draw_notes(self, colour, amplitude):
        axis_h = self.args.geometry[2]
        strip = self.frame[self.top:self.top + axis_h]
        if self.axis is None:
            strip[:] = colour * 255
            return
        intensity = self.axis[:, :, 0:1]
        alpha = self.axis[:, :, 1:2]
        if self.args.reactive_notes:
            release = self.args.note_release
            self.held *= 0.5 ** (1 / (release * float(self.args.fps))) if release else 0
            np.maximum.at(self.held, self.key, np.clip(amplitude * 14, 0, 1))
            active = self.held[self.key]
            light = 0.43 + 0.57 * active
            intensity = intensity * light[None, :, None]
            if self.args.octaves:
                # Only highlight octave partners actually present in the audio.
                neighbours = np.pad(self.held, 12)
                partner = np.maximum(neighbours[:-24], neighbours[24:])[self.key]
                octave = np.minimum(partner, active)
                intensity = intensity * (1 - octave[:, None] * np.array([0.62, 0.02, 0.20]))
        strip[:] = 255 * (intensity * alpha + colour * (1 - alpha))

    def fundamental(self, amplitude):
        # Score observed local maxima, rewarding support at higher harmonics.
        peaks = np.flatnonzero((amplitude > np.roll(amplitude, 1)) &
                               (amplitude >= np.roll(amplitude, -1)) &
                               (amplitude > max(0.005, amplitude.max() * 0.18)) &
                               (self.frequency >= 27) & (self.frequency <= 1800))
        if not peaks.size:
            return None
        score = amplitude[peaks].copy()
        for n in (2, 3, 4, 5):
            index = peaks + round(math.log(n) / self.log_step)
            valid = index < len(amplitude)
            score[valid] += amplitude[index[valid]] / math.sqrt(n)
        return self.frequency[peaks[np.argmax(score)]]

    def render(self, strip):
        args = self.args
        height, colour, amplitude = self.analyse(strip)
        for line in colour[::-1]:
            if args.transients:
                level = line.max(axis=1)
                onset = np.clip(4 * (level - self.previous), 0, 1)
                self.previous = level
                line = line * (1 + args.transients * (onset - 0.32))[:, None]
            self.history.push(np.minimum(255, line * 255).astype(np.uint8))
        self.frame[-self.history.rows:] = self.history.image()
        self.draw_top(height, colour[0])
        self.draw_notes(colour[0], amplitude)
        if args.fundamental:
            hz = self.fundamental(amplitude)
            if hz is not None:
                label = Image.new("RGB", (self.font.size * 9, self.font.size * 2))
                ImageDraw.Draw(label).text((8, 4), f"~{hz:.1f} Hz", "#c4eaff", font=self.font)
                np.maximum(self.frame[:label.height, :label.width], np.asarray(label),
                           out=self.frame[:label.height, :label.width])
        return self.frame


def run(args):
    renderer = Renderer(args)
    width = args.geometry[0]
    rows = args.count + args.count % 2
    channels = 2 if args.phase else 1
    source = ["ffmpeg", "-nostdin", "-v", "error"]
    if args.start:
        source.extend(["-ss", args.start])
    if args.length:
        source.extend(["-t", args.length])
    source.extend(["-i", args.source, "-filter_complex", args.analysis_filter, "-map", "[bins]"])
    if args.length:
        # The transform flushes a partial frame after an exact trim boundary.
        source.extend(["-t", args.length])
    source.extend(["-threads:v", "1", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"])
    block = width * rows * channels * 3
    with subprocess.Popen(source, stdout=subprocess.PIPE) as reader, \
            subprocess.Popen(args.encoder[1:], stdin=subprocess.PIPE) as writer:
        try:
            while data := reader.stdout.read(block):
                if len(data) != block:
                    sys.exit("Incomplete CQT data")
                samples = np.frombuffer(data, np.uint8).reshape(channels, rows, width, 3)
                samples = samples[:, :args.count].reshape(-1, width, 3)
                writer.stdin.write(renderer.render(samples))
            if reader.wait():
                sys.exit("CQT analysis failed")
        except BrokenPipeError:
            # A still or a timed preview stops reading before the track ends.
            reader.kill()
            reader.wait()
        finally:
            reader.stdout.close()
            writer.stdin.close()
        return writer.wait()


if __name__ == "__main__":
    settings = options()
    if not settings.check:
        sys.exit(run(settings))
