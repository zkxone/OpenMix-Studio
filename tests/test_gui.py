import tempfile
import time
import unittest
from pathlib import Path
import numpy as np
import soundfile as sf
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from openmix.gui import Studio
from openmix.player import Player


class Desktop(unittest.TestCase):
    def test_batch(self):
        app = QApplication.instance() or QApplication([])
        win = Studio()
        win.setAttribute(Qt.WA_DontShowOnScreen)
        win.show()
        try:
            with tempfile.TemporaryDirectory() as folder:
                for i in range(2):
                    sf.write(Path(folder) / f"{i}.wav", np.zeros(22050), 22050)
                win.add([folder, folder])
                deadline = time.monotonic() + 90
                while (
                    win.pending or win.player.audio is None
                ) and time.monotonic() < deadline:
                    app.processEvents()
                    time.sleep(0.02)
                self.assertTrue(win.playbtn.isEnabled(), win.errors.toPlainText())
                self.assertEqual(win.table.rowCount(), 2)
                self.assertEqual(win.nextlist.count(), 1)
                win.language()
                self.assertEqual(win.table.horizontalHeaderItem(0).text(), "Track")
                win.seek(0.5)
                win.cue()
                win.seek(0)
                win.nextcue()
                self.assertAlmostEqual(win.pos, 0.5)
                win.cue()
                self.assertFalse(win.current.cues)
                win.wave.scale(128)
                self.assertEqual(win.wave.zoom, 64)
                win.sort()
                win.remove()
                self.assertEqual(len(win.tracks), 1)
        finally:
            win.close()
            win.pool.waitForDone()

    def test_playback_buffer(self):
        p = Player()
        p.audio = np.arange(16, dtype=np.float32).reshape(8, 2)
        out = np.zeros((4, 2))
        p.fill(out, 4, None, None)
        np.testing.assert_equal(out, p.audio[:4])
        self.assertEqual(p.frame, 4)
