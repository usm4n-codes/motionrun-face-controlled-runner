import io
import unittest
import wave
from unittest.mock import Mock
from array import array

from motionrun.audio import Audio, RATE, make_audio


class AudioTests(unittest.TestCase):
    def test_music_updates_only_on_state_changes(self):
        audio = Audio.__new__(Audio)
        audio.available = audio.music_enabled = True
        audio._playing = False
        audio.music_channel = Mock()
        for _ in range(120):
            audio.update(True)
        audio.music_enabled = False
        for _ in range(120):
            audio.update(True)
        audio.music_channel.unpause.assert_called_once()
        audio.music_channel.pause.assert_called_once()

    def test_all_cues_are_valid_audible_pcm(self):
        for kind in ("music", "coin", "jump", "slide", "hit"):
            with self.subTest(kind=kind), wave.open(io.BytesIO(make_audio(kind)), "rb") as source:
                self.assertEqual(source.getframerate(), RATE)
                self.assertEqual(source.getnchannels(), 1)
                self.assertEqual(source.getsampwidth(), 2)
                samples = array("h", source.readframes(source.getnframes()))
                self.assertGreater(max(samples), 1000)
                self.assertLess(max(samples), 32767)
                self.assertLess(abs(samples[0]), 10)
                self.assertLess(abs(samples[-1]), 10)


if __name__ == "__main__":
    unittest.main()
