import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf
from openmix.core import Track
from openmix.timeline import timeline
from openmix.transition import best_shift, plan, render, shortlist, RATE


def track(name, bpm, key):
    return Track(
        name,
        bpm,
        key,
        100,
        -12,
        beats=tuple(np.arange(0, 100, 60 / bpm).tolist()),
        wave=(0.4,) * 1000,
    )


class TransitionTests(unittest.TestCase):
    def setUp(self):
        self.a = track("A", 120, "C major")
        self.b = track("B", 125, "C# major")

    def test_direction(self):
        p = plan(self.a, self.b)
        self.assertEqual((p.bars, p.shift, p.speed), (16, -1, 0.96))
        self.assertIn(p.out_s, self.a.beats)
        self.assertLessEqual(p.out_s + p.seconds, 100)
        self.assertLessEqual(p.in_s + p.seconds * p.speed, 100)
        row = list(timeline([self.a, self.b]))[1]
        self.assertEqual(row["speed_pct"], -4)
        self.assertEqual(row["mix_out_previous_s"], p.out_s)

    def test_reject_and_rank(self):
        far = track("X", 145, "C major")
        self.assertIsNone(plan(self.a, far))
        self.assertEqual(shortlist(self.a, [far, self.b], 1), [self.b])
        self.b.wave = (0,) * 100
        self.assertIsNone(plan(self.a, self.b))

    def test_harmonic(self):
        self.assertEqual(best_shift("C major", "A minor"), 0)
        self.assertEqual(best_shift("Unknown", "B major"), 0)
        self.assertEqual(plan(self.a, track("slow", 60, "A minor")).speed, 1)

    @unittest.skipUnless(shutil.which("ffmpeg"), "FFmpeg unavailable")
    def test_preview_pitch_and_duration(self):
        with tempfile.TemporaryDirectory() as folder:
            for t, hz in [(self.a, 330), (self.b, 440)]:
                t.path = str(Path(folder) / (t.path + ".wav"))
                sf.write(
                    t.path,
                    0.75 * np.sin(np.arange(12000 * 100) * 2 * np.pi * hz / 12000),
                    12000,
                )
            audio, sr = render(self.a, self.b, plan(self.a, self.b))
            self.assertEqual(audio.shape, (32 * RATE, 2))
            self.assertLessEqual(np.max(abs(audio)), 0.971)
            for chunk, hz in [(audio[:sr], 330), (audio[-sr:], 440 * 2 ** (-1 / 12))]:
                self.assertAlmostEqual(
                    np.argmax(abs(np.fft.rfft(chunk[:, 0]))), hz, delta=2
                )
