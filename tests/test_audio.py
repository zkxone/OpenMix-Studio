import csv, json, unittest, tempfile, shutil, subprocess
from pathlib import Path
import numpy as np
import soundfile as sf
from openmix.core import Track, analyze, compatibility, camelot, harmonic, candidates
from openmix.timeline import timeline, export


class Mix(unittest.TestCase):
    def setUp(self):
        self.a = Track("A", 120, "A minor", 60, -14)
        self.b = Track("B", 121, "C major", 60, -15)

    def test_wheel(self):
        self.assertEqual(camelot("A minor"), "8A")
        self.assertEqual(camelot("C major"), "8B")
        self.assertEqual(harmonic("E major", "B major"), 0.9)
        self.assertEqual(harmonic("Unknown", "Unknown"), 0)

    def test_rank(self):
        far = Track("C", 150, "F# major", 60, -35)
        self.assertEqual(candidates(self.a, [self.a, far, self.b]), [self.b, far])
        self.assertEqual(compatibility(self.a, Track("D", 60, "A minor", 60, -14)), 100)

    def test_phrase(self):
        self.a.phrases = (0, 44)
        self.b.phrases = (0, 16)
        good = compatibility(self.a, self.b)
        self.a.phrases = (0, 58)
        self.assertLess(compatibility(self.a, self.b), good)

    def test_overlap(self):
        rows = list(timeline([self.a, self.b]))
        self.assertAlmostEqual(rows[1]["start_s"], 60 - 480 / 121, places=4)
        self.b.bpm = 0
        self.assertEqual(list(timeline([self.a, self.b]))[1]["start_s"], 60)


class Analysis(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.file = cls.root / "节奏.wav"
        t = np.arange(24000 * 20) / 24000
        x = sum(0.1 * np.sin(2 * np.pi * f * t) for f in (261.63, 329.63, 392))
        x += 0.5 * np.exp(-80 * (t % 0.5)) * np.sin(2 * np.pi * 1100 * t)
        sf.write(cls.file, x, 24000)
        cls.track = analyze(cls.file)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_grid_and_key(self):
        t = self.track
        self.assertAlmostEqual(t.bpm, 120, delta=1)
        self.assertAlmostEqual(t.beats[0], 0.5, delta=0.04)
        self.assertEqual(t.key, "C major")
        self.assertEqual(len(t.phrases), 2)
        self.assertTrue(0 < max(t.wave) < 1)

    def test_meter(self):
        p = self.root / "tone.wav"
        sf.write(p, 0.5 * np.sin(2 * np.pi * 1000 * np.arange(96000) / 48000), 48000)
        t = analyze(p)
        self.assertAlmostEqual(t.peak_dbfs, -6.02, delta=0.02)
        self.assertAlmostEqual(t.lufs, -9.03, delta=0.15)

    def test_silence(self):
        p = self.root / "silence.flac"
        sf.write(p, np.zeros((8000, 2)), 16000)
        t = analyze(p)
        self.assertEqual(
            (t.bpm, t.key, t.peak_dbfs, t.lufs), (0, "Unknown", None, None)
        )

    def test_missing(self):
        with self.assertRaises(FileNotFoundError):
            analyze(self.root / "missing.mp3")

    def test_export(self):
        for ext in ["json", "csv"]:
            dst = self.root / ("时间轴." + ext)
            export([self.track], dst)
            with dst.open(encoding="utf-8-sig") as f:
                row = json.load(f)[0] if ext == "json" else next(csv.DictReader(f))
                self.assertEqual(row["track"], str(self.file.resolve()))
                self.assertEqual(row["camelot"], "8B")

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg unavailable")
    def test_aac(self):
        dst = self.root / "test.m4a"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-i", str(self.file), str(dst)], check=True
        )
        self.assertAlmostEqual(analyze(dst).seconds, 20, delta=0.2)
