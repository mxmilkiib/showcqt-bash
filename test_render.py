"""Offline integration checks. All generated media stays in a temporary directory."""

import array
import functools
import http.server
import itertools
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import unittest

from PIL import Image


ROOT = Path(__file__).resolve().parent
ENCODER = ROOT / "showcqt-encode"


class RenderTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.env = dict(os.environ, XDG_CACHE_HOME=temp.name, XDG_CONFIG_HOME=temp.name, HOME=temp.name)

    def invoke(self, *args):
        return subprocess.run(args, cwd=self.work, env=self.env, timeout=60,
                              stdin=subprocess.DEVNULL, capture_output=True)

    def command(self, *args, fail=False):
        result = self.invoke(*args)
        self.assertEqual(result.returncode == 0, not fail,
                         (result.stdout + result.stderr)[-2000:].decode(errors="replace"))
        return result.stdout

    def error(self, *args):
        result = self.invoke(*args)
        self.assertNotEqual(result.returncode, 0,
                            (result.stdout + result.stderr)[-2000:].decode(errors="replace"))
        return result.stderr

    def ffmpeg(self, *args):
        return self.command("ffmpeg", "-v", "error", *args)

    def sources(self):
        self.ffmpeg("-f", "lavfi", "-i", "testsrc2=s=320x180:d=0.32",
                    "-f", "lavfi", "-i", "sine=frequency=880:duration=0.32",
                    "-c:v", "libx264", "-c:a", "aac", "background.mp4")
        self.ffmpeg("-f", "lavfi", "-i", "sine=frequency=440:duration=0.8",
                    "mono track.wav")

    def check_render(self, output, size, fps, duration, tone=440):
        info = json.loads(self.command("ffprobe", "-v", "error", "-show_streams",
                                       "-of", "json", output))
        video, audio = info["streams"]
        self.assertEqual((video["codec_name"], audio["codec_name"]), ("h264", "aac"))
        self.assertEqual((video["width"], video["height"]), size)
        self.assertEqual(video["r_frame_rate"], f"{fps}/1")
        for stream in video, audio:
            self.assertAlmostEqual(float(stream["duration"]), duration, delta=0.09)
        # A background soundtrack must not replace the requested tone.
        samples = array.array("h", self.ffmpeg("-i", output, "-vn", "-ac", "1",
                                               "-ar", "8000", "-f", "s16le", "-"))
        clip = samples[400:2000]
        crossings = sum(a < 0 <= b for a, b in zip(clip, clip[1:]))
        self.assertAlmostEqual(crossings * 8000 / len(clip), tone, delta=10)

    def test_short_video_background_and_legacy_modes(self):
        self.sources()
        for name, flags, fps in [
            ("showcqt-encode", ["--quality", "preview", "--yt-bg"], 24),
            ("showcqtbar-encode", [], 60),
            ("showcqtlow-encode", [], 60),
        ]:
            with self.subTest(name=name):
                output = name + ".mp4"
                self.command(ROOT / name, *flags, "background.mp4", "mono track.wav", output)
                self.check_render(output, (1920, 1080), fps, 0.8)

    def test_still_portrait_and_square(self):
        self.sources()
        self.ffmpeg("-i", "background.mp4", "-frames:v", "1", "-threads", "1", "still.png")
        for opts, size in [
            (["--bar", "--vertical", "--left-hue", "60"], (1080, 1920)),
            (["--res", "square", "--basefreq", "55", "--endfreq", "8000"], (1080, 1080)),
        ]:
            with self.subTest(size=size):
                self.command(ENCODER, *opts, "--fps", "30", "--quality", "preview",
                             "--trim-len", "0.4", "--bg", "still.png", "mono track.wav", f"{size[1]}.mp4")
                self.check_render(f"{size[1]}.mp4", size, 30, 0.4)

    def test_frequency_position(self):
        self.ffmpeg("-f", "lavfi", "-i", "color=black:s=320x180",
                    "-frames:v", "1", "-threads", "1", "black.png")
        for tone, opts, low, high in [
            (55, [], 20.015231264080075, 20495.596814417997),
            (440, ["--basefreq", "110", "--endfreq", "1760"], 110, 1760),
        ]:
            with self.subTest(tone=tone):
                self.ffmpeg("-f", "lavfi", "-i", f"sine=frequency={tone}:duration=0.6",
                            f"{tone}.wav")
                self.command(ENCODER, "--quality", "preview", "--bar", *opts,
                             "--bg", "black.png", f"{tone}.wav", f"{tone}.mp4")
                # Sum luminance just above the axis, excluding the note labels.
                pixels = self.ffmpeg("-ss", "0.25", "-i", f"{tone}.mp4", "-frames:v", "1",
                                     "-vf", "crop=1920:16:0:498,format=gray", "-f", "rawvideo", "-")
                strength = [sum(pixels[x::1920]) for x in range(1920)]
                peak = max(strength)
                self.assertGreater(peak, 0)
                bright = [x for x, value in enumerate(strength) if value >= peak * 0.9]
                expected = 1920 * math.log(tone / low) / math.log(high / low) - 0.5
                self.assertAlmostEqual(sum(bright) / len(bright), expected, delta=4)
        self.command(ENCODER, "--bg", "black.png", "black.png", "no-audio.mp4", fail=True)

    def test_argument_errors_and_overwrite(self):
        self.sources()
        before = (self.work / "background.mp4").read_bytes()
        help_text = self.command(ENCODER)
        self.assertIn(b"Usage:", help_text)
        self.assertIn(b"--bg URL [OUTPUT]", help_text)
        self.assertIn(b"--no-auto-rename", help_text)
        for args, message in [
            (("--quality", "preview"), b"missing required audio input"),
            (("--bg",), b"missing required input: expected URL or BACKGROUND AUDIO"),
            (("--bg", "background.mp4"), b"missing required audio input after background"),
            (("--count",), b"missing value for --count"),
        ]:
            with self.subTest(args=args):
                self.assertIn(message, self.error(ENCODER, *args))
        for opts in [["--count", "0"], ["--sono-h", "101"], ["--trim-start", "2"],
                     ["--basefreq", "400", "--endfreq", "200"]]:
            self.command(ENCODER, *opts, "--bg", "background.mp4", "mono track.wav", "bad.mp4", fail=True)
        self.assertFalse((self.work / "bad.mp4").exists())
        self.command(ENCODER, "--overwrite", "--bg", "background.mp4", "mono track.wav",
                     "background.mp4", fail=True)
        self.command(ENCODER, "--print-cmd", "https://example.invalid/input",
                     "background.mp4", fail=True)
        printed = self.command(ENCODER, "--print-cmd", "--bg", "background.mp4",
                               "mono track.wav", "planned.mp4")
        self.assertIn(b"ffmpeg -nostdin ", printed)
        self.assertNotIn(b"color=black", printed)
        self.assertEqual(before, (self.work / "background.mp4").read_bytes())
        self.command(ENCODER, "--quality", "preview", "--bg", "background.mp4",
                     "mono track.wav", "out.mp4")
        self.check_render("out.mp4", (1920, 1080), 24, 0.8)
        self.command(ENCODER, "--quality", "preview", "--res", "square",
                     "--bg", "background.mp4", "mono track.wav", "out.mp4")
        self.check_render("out.mp4", (1920, 1080), 24, 0.8)
        self.check_render("out-1.mp4", (1080, 1080), 24, 0.8)
        printed = self.command(ENCODER, "--print-cmd", "--bg", "background.mp4",
                               "mono track.wav", "out.mp4")
        self.assertIn(b"out-2.mp4", printed)
        planned = self.command(ENCODER, "--dry-run", "--bg", "background.mp4",
                               "mono track.wav", "out.mp4")
        self.assertIn(b"Output: out-2.mp4", planned)
        strict = self.error(ENCODER, "--no-auto-rename", "--bg", "background.mp4",
                            "mono track.wav", "out.mp4")
        self.assertIn(b"Output exists: out.mp4", strict)
        self.command(ENCODER, "--overwrite", "--quality", "preview", "--res", "square",
                     "--bg", "background.mp4", "mono track.wav", "out.mp4")
        self.check_render("out.mp4", (1080, 1080), 24, 0.8)

    def test_black_background_input_modes(self):
        self.ffmpeg("-f", "lavfi", "-i", "sine=frequency=440:duration=0.8",
                    "mono track.wav")
        printed = self.command(ENCODER, "--quality", "preview", "--print-cmd",
                               "mono track.wav", "planned.mp4")
        self.assertIn(b"color=black:s=1920x1080:r=24", printed)
        for flags in (["--yt-bg"], ["--background", "ignored.png"]):
            with self.subTest(flags=flags):
                self.command(ENCODER, "--no-bg", *flags, "--dry-run",
                             "mono track.wav", "bad.mp4", fail=True)
        for flags, positional, expected in [
            ([], ["mono track.wav", "planned.mp4"], b"Background: none (black)"),
            (["--no-bg"], ["mono track.wav", "planned.mp4"], b"Background: none (black)"),
            (["--bg"], ["ignored.png", "mono track.wav", "planned.mp4"], b"Background: ignored.png"),
            (["--bg", "--no-bg"], ["mono track.wav", "planned.mp4"], b"Background: none (black)"),
            (["--no-bg", "--bg"], ["ignored.png", "mono track.wav", "planned.mp4"], b"Background: ignored.png"),
            (["--background", "ignored.png"], ["mono track.wav", "planned.mp4"], b"Background: ignored.png"),
        ]:
            with self.subTest(flags=flags):
                plan = self.command(ENCODER, *flags, "--dry-run", *positional)
                self.assertIn(expected, plan)
        self.command(ENCODER, "--quality", "preview", "--trim-start", "0",
                     "--trim-len", "0.4", "--no-bg", "mono track.wav", "black-bg.mp4")
        self.check_render("black-bg.mp4", (1920, 1080), 24, 0.4)
        video = json.loads(self.command("ffprobe", "-v", "error", "-select_streams", "v",
                                        "-show_streams", "-of", "json", "black-bg.mp4"))["streams"][0]
        self.assertEqual(video["sample_aspect_ratio"], "1:1")
        raw = self.ffmpeg("-ss", "0.25", "-i", "black-bg.mp4", "-frames:v", "1",
                          "-pix_fmt", "rgb24", "-f", "rawvideo", "-")
        frame = Image.frombytes("RGB", (1920, 1080), raw)
        self.assertLess(max(frame.getpixel((8, 8))), 8)

    def test_archive_stereo_and_black_level(self):
        self.ffmpeg("-f", "lavfi", "-i", "color=black:s=320x180",
                    "-frames:v", "1", "-threads", "1", "black.png")
        self.ffmpeg("-f", "lavfi", "-i",
                    "aevalsrc=0.1*sin(2*PI*440*t)|0.1*sin(2*PI*880*t):d=0.6", "stereo.wav")
        for output, options, fmt in [
            ("deep.mp4", ["--depth", "10"], "yuv420p10le"),
            ("archive.mkv", ["--archive"], "yuv444p10le"),
        ]:
            self.command(ENCODER, "--quality", "preview", "--analysis", "bass", "--bar",
                         "--stereo", "split", "--palette", "tide", "--persistence", "2",
                         "--decay", "0.7", "--axis", "notes", "--a4", "432",
                         "--temperament", "just", *options, "--bg", "black.png", "stereo.wav", output)
            video, audio = json.loads(self.command("ffprobe", "-v", "error", "-show_streams",
                                                    "-of", "json", output))["streams"]
            self.assertEqual(video["pix_fmt"], fmt)
            for y, expected in [(498, 856), (566, 1048)]:
                strip = self.ffmpeg("-ss", "0.25", "-i", output, "-frames:v", "1", "-vf",
                                     f"crop=1920:16:0:{y},format=gray", "-f", "rawvideo", "-")
                self.assertLess(sum(strip) / len(strip), 10)
                self.assertGreater(max(strip), 40)
                self.assertAlmostEqual(strip.index(max(strip)) % 1920, expected, delta=10)
        self.assertEqual((video["codec_name"], audio["codec_name"]), ("ffv1", "flac"))
        self.assertEqual(self.ffmpeg("-i", "stereo.wav", "-f", "s16le", "-"),
                         self.ffmpeg("-i", "archive.mkv", "-vn", "-f", "s16le", "-"))

    def test_planning_and_comparison(self):
        plan = self.command(ENCODER, "--profile", "garage", "--quality", "preview",
                            "--dry-run", "https://example.invalid/no-download")
        self.assertIn(b"24 fps", plan)
        self.assertIn(b"3840 bins", plan)
        self.assertFalse((self.work / "showcqt-encode").exists())
        self.sources()
        self.command(ENCODER, "--profile", "garage", "--sheet", "0.4", "--bg",
                     "background.mp4", "mono track.wav", "compare.png")
        self.command(ENCODER, "--profile", "garage", "--sheet", "0.4", "--no-bg",
                     "mono track.wav", "black-compare.png")
        self.assertGreater((self.work / "black-compare.png").stat().st_size, 0)
        with Image.open(self.work / "compare.png") as image:
            # Ignore the captions: the actual spectral images should differ.
            panels = [image.crop((x, 52, x+800, 502)).tobytes() for x in (12, 824, 1636)]
            self.assertEqual(len(set(panels)), 3)
        result = self.command(ENCODER, "--quality", "preview", "--estimate", "--bg",
                              "background.mp4", "mono track.wav", "sample.mp4")
        self.assertIn(b"Estimate for", result)
        self.assertFalse((self.work / "sample.mp4").exists())

    def test_youtube_qhd_uhd_encoding(self):
        Image.new("RGB", (320, 180)).save(self.work / "black.png")
        self.ffmpeg("-f", "lavfi", "-i", "sine=frequency=440:duration=1.4", "tone.wav")
        self.command(ENCODER, "--res", "qhd", "--youtube", "--quality", "preview",
                     "--trim-start", "0", "--trim-len", "1.3",
                     "--bg", "black.png", "tone.wav", "qhd.mp4")
        probe = json.loads(self.command("ffprobe", "-v", "error", "-show_streams",
                                        "-of", "json", "qhd.mp4"))
        video, audio = probe["streams"]
        self.assertEqual((video["codec_name"], video["profile"]), ("h264", "High"))
        self.assertEqual((video["width"], video["height"], video["pix_fmt"]),
                         (2560, 1440, "yuv420p"))
        self.assertEqual(video["r_frame_rate"], "24/1")
        self.assertEqual((audio["codec_name"], audio["profile"], audio["sample_rate"]),
                         ("aac", "LC", "48000"))
        payload = (self.work / "qhd.mp4").read_bytes()
        self.assertGreaterEqual(payload.find(b"moov"), 0)
        self.assertLess(payload.find(b"moov"), payload.find(b"mdat"))
        self.assertIn(b"elst", payload)
        ctts = payload.find(b"ctts")
        self.assertGreaterEqual(ctts, 0)
        self.assertEqual(payload[ctts + 4], 1)
        samples = array.array("h", self.ffmpeg("-i", "qhd.mp4", "-vn", "-ac", "1",
                                               "-f", "s16le", "-"))
        first = next((i for i, sample in enumerate(samples) if abs(sample) > 500), len(samples))
        self.assertLess(first, 100)
        frames = json.loads(self.command(
            "ffprobe", "-v", "error", "-select_streams", "v",
            "-show_entries", "frame=key_frame,pict_type,pts_time", "-of", "json",
            "qhd.mp4"))["frames"]
        key_times = [float(frame["pts_time"]) for frame in frames if frame["key_frame"]]
        self.assertGreaterEqual(len(key_times), 3)
        for actual, expected in zip(key_times, (0.0, 0.5, 1.0)):
            self.assertAlmostEqual(actual, expected, places=3)
        types = [frame["pict_type"] for frame in frames]
        consecutive_b = max((len(list(group)) for kind, group in itertools.groupby(types)
                             if kind == "B"), default=0)
        self.assertEqual(consecutive_b, 2)

        self.command(ENCODER, "--res", "uhd", "--youtube", "--quality", "preview",
                     "--fps", "1", "--trim-start", "0", "--trim-len", "1.1",
                     "--bg", "black.png", "tone.wav", "uhd.mp4")
        video = json.loads(self.command("ffprobe", "-v", "error", "-select_streams", "v",
                                        "-show_streams", "-of", "json", "uhd.mp4"))["streams"][0]
        self.assertEqual((video["profile"], video["width"], video["height"],
                          video["pix_fmt"]), ("High", 3840, 2160, "yuv420p"))
        plan = self.command(ENCODER, "--res", "qhd", "--vertical", "--youtube",
                            "--dry-run", "--bg", "background", "audio", "portrait.mp4")
        self.assertIn(b"1440x2560", plan)
        self.assertIn(b"30-frame GOP", plan)
        fractional = self.command(ENCODER, "--youtube", "--fps", "30000/1001",
                                  "--dry-run", "--bg", "background", "audio", "fractional.mp4")
        self.assertIn(b"15-frame GOP", fractional)

    def test_youtube_validation(self):
        for flags, output in [
            (["--archive"], "upload.mp4"), (["--audio", "flac"], "upload.mp4"),
            (["--depth", "10"], "upload.mp4"), (["--sheet", "0.5"], "upload.mp4"),
            ([], "upload.mkv"), ([], "upload.mov"),
        ]:
            with self.subTest(flags=flags, output=output):
                self.command(ENCODER, "--youtube", *flags, "--dry-run",
                             "background", "audio", output, fail=True)

    def test_waterfall_tracks_channel_energy_down_to_last_row(self):
        Image.new("RGB", (320, 180)).save(self.work / "black.png")
        # The 220 Hz left tone stops as the 880 Hz right tone starts.
        # A common 440 Hz tone stays white throughout.
        self.ffmpeg("-f", "lavfi", "-i",
                    r"aevalsrc=0.14*sin(2*PI*220*t)*lt(t\,0.4)+0.11*sin(2*PI*440*t)"
                    r"|0.14*sin(2*PI*880*t)*gt(t\,0.4)+0.11*sin(2*PI*440*t):d=1.5:s=48000",
                    "tones.wav")
        self.command(ENCODER, "--profile", "waterfall", "--quality", "preview", "--crf", "14",
                     "--fps", "30", "--count", "15", "--bg", "black.png", "tones.wav", "fall.mp4")
        raw = self.ffmpeg("-ss", "1.3", "-i", "fall.mp4", "-frames:v", "1",
                          "-pix_fmt", "rgb24", "-f", "rawvideo", "-")
        frame = Image.frombytes("RGB", (1920, 1080), raw)
        # Check both dotted guides in silent bins, not just the lettering.
        grey = frame.convert("L")
        for x in (0, 1600):
            for y in (524, 554):
                self.assertGreater(grey.crop((x, y, x+320, y+2)).getextrema()[0], 180)
                dots = grey.crop((x, y-1, x+320, y)).histogram()
                self.assertTrue(40 < sum(dots[160:]) < 140)
        for y in (508, 570):
            red, green, blue = frame.getpixel((1048, y))
            self.assertGreater(blue, green + 25)
            self.assertGreater(green, red + 15)
            self.assertLess(max(frame.getpixel((664, y))), 20)
        red, green, blue = frame.getpixel((664, 1078))
        self.assertGreater(red, green + 25)
        self.assertGreater(green, blue + 15)
        self.assertLess(max(frame.getpixel((1048, 1078))), 20)
        for y in (508, 570, 1078):
            shared = frame.getpixel((856, y))
            self.assertGreater(min(shared), 150)
            self.assertLess(max(shared) - min(shared), 15)

    def test_phosphor_phase_notes_and_fade(self):
        Image.new("RGB", (320, 180)).save(self.work / "black.png")
        # Left-only A3, inverted A4, shared A5 and right-only A6.
        self.ffmpeg("-f", "lavfi", "-i",
                    "aevalsrc=0.12*(sin(2*PI*220*t)+sin(2*PI*440*t)+sin(2*PI*880*t))"
                    "|0.12*(sin(2*PI*1760*t)-sin(2*PI*440*t)+sin(2*PI*880*t)):d=1.4:s=48000",
                    "phase.wav")
        self.command(ENCODER, "--profile", "phosphor", "--phase", "--fundamental",
                     "--history", "1", "--fade", "0.8", "--crf", "13", "--fps", "20",
                     "--bg", "black.png", "phase.wav", "phase.mp4")
        raw = self.ffmpeg("-ss", "1.15", "-i", "phase.mp4", "-frames:v", "1",
                          "-pix_fmt", "rgb24", "-f", "rawvideo", "-")
        frame = Image.frombytes("RGB", (1920, 1080), raw)
        left, inverted, shared, right = [frame.getpixel((x, 580)) for x in (664, 856, 1048, 1240)]
        self.assertGreater(left[0], left[2] + 60)
        self.assertGreater(right[2], right[0] + 60)
        self.assertGreater(min(inverted[0], inverted[2]), inverted[1] + 50)
        self.assertLess(max(shared) - min(shared), 15)
        self.assertGreater(min(shared), 2 * max(frame.getpixel((1048, 1050))))
        self.assertGreater(frame.getpixel((856, 524))[1], frame.getpixel((1440, 524))[1] + 60)
        self.assertGreater(frame.crop((0, 0, 220, 48)).convert("L").getextrema()[1], 150)

    def test_waterfall_colours_peaks_and_render_scale(self):
        plan = self.command(ENCODER, "--waterfall", "--render-scale", "50",
                            "--dry-run", "--bg", "background", "audio", "plan.mp4")
        self.assertIn(b"960 bins", plan)
        Image.new("RGB", (320, 180)).save(self.work / "black.png")
        self.ffmpeg("-f", "lavfi", "-i",
                    "aevalsrc=0.14*sin(2*PI*220*t)+0.12*sin(2*PI*440*t)"
                    "|0.12*sin(2*PI*440*t)+0.14*sin(2*PI*1760*t):d=1.4:s=48000",
                    "tones.wav")
        self.command(ENCODER, "--quality", "preview", "--fps", "20", "--trim-start", "0",
                     "--trim-len", "1.2", "--waterfall", "--weighting", "flat",
                     "--compression", "75", "--left-color", "ff0000", "--mid-color", "00ff00",
                     "--right-color", "0000ff", "--peaks", "1", "--peak-color", "ff00ff",
                     "--render-scale", "50", "--crf", "13", "--bg", "black.png", "tones.wav", "colour.mp4")
        video = json.loads(self.command("ffprobe", "-v", "error", "-select_streams", "v",
                                        "-show_streams", "-of", "json", "colour.mp4"))["streams"][0]
        self.assertEqual((video["width"], video["height"]), (1920, 1080))
        raw = self.ffmpeg("-i", "colour.mp4", "-ss", "1", "-frames:v", "1",
                          "-pix_fmt", "rgb24", "-f", "rawvideo", "-")
        frame = Image.frombytes("RGB", (1920, 1080), raw)
        left, shared, right = [frame.getpixel((x, 570)) for x in (664, 856, 1240)]
        self.assertGreater(left[0], left[1] + 80)
        self.assertGreater(left[0], left[2] + 40)
        self.assertGreater(shared[1], shared[0] + 60)
        self.assertGreater(shared[1], shared[2] + 60)
        self.assertGreater(right[2], right[0] + 80)
        self.assertGreater(right[2], right[1] + 40)
        blue = [frame.getpixel((x, 570))[2] for x in range(656, 673)]
        maximum = max(blue)
        centre = sum(656 + i for i, value in enumerate(blue) if value == maximum) / blue.count(maximum)
        self.assertAlmostEqual(centre, 663.5, delta=1.5)
        self.assertGreater(maximum, 25)
        self.assertLess(right[0], 30)
        stride = 1920 * 3
        rows = [max(raw[y * stride:(y + 1) * stride]) > 8 for y in range(1080)]
        lower = max((y for y in range(564, 1080) if rows[y]), default=None)
        self.assertIsNotNone(lower)
        self.assertGreater(lower - 563, 12)
        self.assertLess(lower - 563, 36)

    def test_waterfall_effect_validation(self):
        for flags in (["--waterfall", "--fade", "1.2"], ["--bar", "--phase"],
                      ["--waterfall", "--history", "0"], ["--waterfall", "--bloom", "nan"],
                      ["--waterfall", "--left-color", "red"], ["--waterfall", "--peaks", "1.1"],
                      ["--waterfall", "--peak-range", "-1"], ["--waterfall", "--render-scale", "20"]):
            with self.subTest(flags=flags):
                self.command(ENCODER, *flags, "--dry-run", "https://example.invalid", fail=True)

    def fake_playlist(self):
        payload = json.dumps({
            "_type": "playlist",
            "title": "Example Playlist",
            "entries": [
                {"_type": "url", "ie_key": "Youtube", "id": "abc123",
                 "url": "https://www.youtube.com/watch?v=abc123", "title": "First Song"},
                {"_type": "url", "ie_key": "Youtube", "id": "def456",
                 "url": "https://www.youtube.com/watch?v=def456", "title": "Second Song"},
            ],
        })
        fake = self.work / "yt-dlp"
        fake.write_text(
            "#!/usr/bin/env python3\n"
            "import json, shutil, sys\n"
            f"payload = json.loads({payload!r})\n"
            "if '--flat-playlist' in sys.argv:\n"
            "    numbered = list(enumerate(payload['entries'], 1))\n"
            "    if '-I' in sys.argv:\n"
            "        spec = sys.argv[sys.argv.index('-I') + 1]\n"
            "        if spec.isdigit():\n"
            "            numbered = [item for item in numbered if item[0] == int(spec)]\n"
            "    for position, entry in numbered:\n"
            "        row = (position, entry['id'], entry['title'], entry['url'], entry['ie_key'], payload['title'])\n"
            "        print('\\t'.join(json.dumps(field) for field in row))\n"
            "else:\n"
            "    output = sys.argv[sys.argv.index('--output') + 1].replace('%(ext)s', 'wav')\n"
            "    shutil.copyfile('mono track.wav', output)\n"
            "    print(output)\n",
            encoding="utf-8")
        fake.chmod(0o755)
        self.env["PATH"] = str(self.work) + os.pathsep + self.env.get("PATH", "")

    def test_playlist_dry_run_backgrounds_and_collisions(self):
        self.fake_playlist()
        self.assertIn(b"Expected a playlist URL", self.error(ENCODER, "--playlist"))
        output_dir = self.work / "playlist output"
        result = self.invoke(ENCODER, "--playlist", "https://www.youtube.com/playlist?list=PLTEST",
                             "--output-dir", str(output_dir), "--quality", "preview", "--dry-run")
        self.assertEqual(result.returncode, 0, (result.stdout + result.stderr).decode(errors="replace"))
        self.assertIn(b"Playlist: Example Playlist (2 videos)", result.stderr)
        self.assertIn(b"https://www.youtube.com/watch?v=abc123", result.stdout)
        self.assertIn(b"Background: none (black)", result.stdout)
        self.assertIn(b"001_First_Song.mp4", result.stdout)
        self.assertFalse(output_dir.exists())

        result = self.invoke(ENCODER, "--playlist", "https://www.youtube.com/playlist?list=PLTEST",
                             "--output-dir", str(output_dir), "--quality", "preview", "--dry-run", "--bg")
        self.assertEqual(result.returncode, 0, (result.stdout + result.stderr).decode(errors="replace"))
        self.assertIn(b"Audio: https://www.youtube.com/watch?v=abc123\n"
                      b"Background: https://www.youtube.com/watch?v=abc123", result.stdout)

        result = self.invoke(ENCODER, "--playlist", "https://www.youtube.com/playlist?list=PLTEST",
                             "--output-dir", str(output_dir), "--background", "shared.png",
                             "--quality", "preview", "--dry-run")
        self.assertEqual(result.returncode, 0, (result.stdout + result.stderr).decode(errors="replace"))
        self.assertIn(b"Audio: https://www.youtube.com/watch?v=abc123\n"
                      b"Background: shared.png", result.stdout)

        result = self.invoke(ENCODER, "--playlist", "https://www.youtube.com/playlist?list=PLTEST",
                             "--output-dir", str(output_dir), "--playlist-items", "2",
                             "--quality", "preview", "--dry-run")
        self.assertEqual(result.returncode, 0, (result.stdout + result.stderr).decode(errors="replace"))
        self.assertIn(b"Playlist: Example Playlist (1 video)", result.stderr)
        self.assertIn(b"002_Second_Song.mp4", result.stdout)
        self.assertNotIn(b"001_First_Song.mp4", result.stdout)

        output_dir.mkdir()
        (output_dir / "001_First_Song.mp4").write_bytes(b"existing")
        result = self.invoke(ENCODER, "--playlist", "https://www.youtube.com/playlist?list=PLTEST",
                             "--output-dir", str(output_dir), "--quality", "preview", "--dry-run")
        self.assertEqual(result.returncode, 0, (result.stdout + result.stderr).decode(errors="replace"))
        self.assertIn(b"001_First_Song-1.mp4", result.stdout)
        for flags in (["--overwrite"], ["--output", "one.mp4"], ["positional"],
                      ["--output-dir"], ["--playlist-items"]):
            with self.subTest(flags=flags):
                result = self.invoke(ENCODER, "--playlist", "https://www.youtube.com/playlist?list=PLTEST", *flags)
                self.assertNotEqual(result.returncode, 0)
        result = self.invoke(ENCODER, "--playlist", "https://www.youtube.com/playlist?list=PLTEST",
                             "--output-dir", str(output_dir), "--archive", "--dry-run")
        self.assertEqual(result.returncode, 0, (result.stdout + result.stderr).decode(errors="replace"))
        self.assertIn(b"001_First_Song.mkv", result.stdout)
        result = self.invoke(ENCODER, "--playlist", "https://www.youtube.com/playlist?list=PLTEST",
                             "--output-dir", str(output_dir), "--profile", "waterfall", "--dry-run")
        self.assertEqual(result.returncode, 0, (result.stdout + result.stderr).decode(errors="replace"))
        self.assertIn(b"8-bit waterfall", result.stdout)

    def test_playlist_continues_after_item_failure(self):
        self.ffmpeg("-f", "lavfi", "-i", "sine=frequency=440:duration=0.8", "mono track.wav")
        self.fake_playlist()
        output_dir = self.work / "playlist output"
        output_dir.mkdir()
        (output_dir / "001_First_Song.mp4").write_bytes(b"existing")
        result = self.invoke(ENCODER, "--playlist", "https://www.youtube.com/playlist?list=PLTEST",
                             "--output-dir", str(output_dir), "--quality", "preview",
                             "--no-auto-rename", "--trim-start", "0", "--trim-len", "0.4")
        self.assertEqual(result.returncode, 1, (result.stdout + result.stderr).decode(errors="replace"))
        self.assertIn(b"Playlist finished with 1 failed item(s)", result.stderr)
        self.assertIn(b"Output exists:", result.stderr)
        self.assertFalse((output_dir / "001_First_Song-1.mp4").exists())
        self.assertGreater((output_dir / "002_Second_Song.mp4").stat().st_size, 0)

    @unittest.skipUnless(shutil.which("yt-dlp"), "URL checks need yt-dlp")
    def test_url_cache(self):
        self.sources()
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=self.work)
        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            url = f"http://127.0.0.1:{server.server_port}/background.mp4"
            try:
                black = self.command(ENCODER, "--print-cmd", url, "black-url.mp4")
                self.assertIn(b"color=black", black)
                cache = self.work / "showcqt-encode"
                self.assertTrue(list(cache.glob("*/audio.*")))
                self.assertFalse(list(cache.glob("*/video.*")))
                self.command(ENCODER, "--quality", "preview", "--bg", url, "still.mp4")
                self.check_render("still.mp4", (1920, 1080), 24, 0.32, tone=880)
                audio, = cache.glob("*/audio.*")
                audio.rename(audio.with_suffix(".part"))
                self.command(ENCODER, "--print-cmd", "--yt-bg", url, "fresh.mp4")
                self.assertTrue(audio.exists())
                modified = audio.stat().st_mtime_ns
                self.command(ENCODER, "--print-cmd", "--no-cache", "--yt-bg", url, "bypass.mp4")
                self.assertEqual(audio.stat().st_mtime_ns, modified)
            finally:
                server.shutdown()
        self.command(ENCODER, "--quality", "preview", "--yt-bg", url, "cached.mp4")
        self.check_render("cached.mp4", (1920, 1080), 24, 0.32, tone=880)


if __name__ == "__main__":
    unittest.main(verbosity=2)
