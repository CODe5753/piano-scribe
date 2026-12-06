import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np
from transkun.Data import Note

from piano_scribe.transcription import _merge_event, _read_window, transcribe


class TranscriptionTests(unittest.TestCase):
    def test_windows_extend_both_edges_with_silence(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "samples.wav"
            samples = np.array([4096, -8192, 16384], dtype="<i2")
            with wave.open(str(path), "wb") as writer:
                writer.setparams((1, 2, 44100, 0, "NONE", "NONE"))
                writer.writeframes(samples.tobytes())
            with wave.open(str(path), "rb") as reader:
                np.testing.assert_array_equal(_read_window(reader, -2, 4), [0, 0, 0.125, -0.25])
                np.testing.assert_array_equal(_read_window(reader, 1, 4), [-0.25, 0.5, 0, 0])

    def test_seam_joins_a_held_note_and_keeps_a_repeated_attack(self):
        notes = [Note(7.7, 8.0, 65, 72, hasOffset=False)]
        _merge_event(notes, Note(7.99, 8.3, 65, 75, hasOnset=False))
        _merge_event(notes, Note(8.31, 8.4, 65, 80))
        self.assertEqual([(n.start, n.end, n.velocity) for n in notes], [(7.7, 8.3, 72), (8.31, 8.4, 80)])
        self.assertTrue(notes[0].hasOffset)

    def test_silence_creates_no_midi(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "silence.wav"
            output = Path(folder) / "result.mid"
            with wave.open(str(source), "wb") as writer:
                writer.setparams((1, 2, 44100, 0, "NONE", "NONE"))
                writer.writeframes(bytes(2 * 44100))
            with self.assertRaisesRegex(ValueError, "피아노 음"):
                transcribe(source, output)
            self.assertFalse(output.exists())
