"""Original synthesized soundtrack and cues; no downloaded audio assets."""
import io
import os
import wave

import numpy as np

RATE = 22050


def make_audio(kind):
    duration = {"music": 16, "coin": 0.24, "jump": 0.24, "slide": 0.28, "hit": 0.55}[kind]
    t = np.arange(int(RATE * duration)) / RATE
    tau = 2 * np.pi
    if kind == "music":
        notes = np.array([220, 261.63, 329.63, 392, 329.63, 261.63, 196, 261.63])
        phase = tau * notes[(t * 2).astype(int) % len(notes)] * t
        pluck = np.exp(-(t % 0.5) * 9) * (np.sin(phase) + 0.25 * np.sin(phase * 2))
        pad = (np.sin(tau * 110 * t) + np.sin(tau * 164.813778 * t)) * 0.09
        drum_t = t % 1
        drum = np.exp(-drum_t * 25) * np.sin(tau * (65 * drum_t - 16 * drum_t ** 2))
        fade = np.minimum(1, np.minimum(t / 0.08, (duration - t) / 0.08))
        value = (0.16 * pluck + pad + 0.12 * drum) * fade
    else:
        if kind == "coin":
            value = 0.4 * (np.sin(tau * 1046.5 * t) + 0.35 * np.sin(tau * 1568 * t))
        elif kind in ("jump", "slide"):
            start, sweep, volume = (320, 1200, 0.35) if kind == "jump" else (550, -650, 0.25)
            value = volume * np.sin(tau * (start * t + sweep * t * t))
        else:
            value = 0.45 * (np.sin(tau * 65 * t) + 0.25 * np.sin(tau * 93 * t))
        value *= np.sin(np.pi * t / duration) ** 2
    stream = io.BytesIO()
    with wave.open(stream, "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(RATE)
        output.writeframes((np.clip(value, -1, 1) * 32767).astype("<i2").tobytes())
    return stream.getvalue()


class Audio:
    def __init__(self):
        self.available = False
        self.error = ""
        self.music_enabled = True
        self.effects_enabled = True
        self._playing = False
        try:
            os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
            from pygame import mixer
            mixer.init(frequency=RATE, size=-16, channels=1, buffer=512)
            self.mixer = mixer
            self.sounds = {kind: mixer.Sound(file=io.BytesIO(make_audio(kind)))
                           for kind in ("music", "coin", "jump", "slide", "hit")}
            self.music_channel = mixer.Channel(0)
            self.effect_channel = mixer.Channel(1)
            self.music_channel.set_volume(0.28)
            self.effect_channel.set_volume(0.55)
            self.music_channel.play(self.sounds["music"], loops=-1)
            self.music_channel.pause()
            self.available = True
        except Exception as exc:
            # Audio device errors must not prevent playing the game.
            self.error = str(exc)

    def update(self, playing):
        playing = bool(playing and self.music_enabled)
        if self.available and playing != self._playing:
            self._playing = playing
            (self.music_channel.unpause if playing else self.music_channel.pause)()

    def play(self, kind):
        if self.available and self.effects_enabled:
            self.effect_channel.play(self.sounds[kind])

    def close(self):
        if self.available:
            self.mixer.quit()
