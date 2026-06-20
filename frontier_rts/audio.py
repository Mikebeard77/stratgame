from __future__ import annotations

import math
from array import array

import pygame


class AudioManager:
    def __init__(self) -> None:
        self.enabled = False
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            self.sounds = {
                "select": _tone(660, 0.05, 0.16),
                "command": _tone(520, 0.06, 0.18),
                "harvest": _tone(760, 0.04, 0.12),
                "deposit": _tone(880, 0.05, 0.13),
                "attack": _tone(170, 0.06, 0.16),
                "train": _tone(690, 0.08, 0.18),
                "build_complete": _tone(780, 0.12, 0.2),
                "wave": _tone(250, 0.18, 0.22),
                "victory": _tone(920, 0.22, 0.22),
                "defeat": _tone(120, 0.28, 0.22),
            }
            self.enabled = True
        except pygame.error:
            self.enabled = False

    def play(self, name: str) -> None:
        if not self.enabled:
            return
        sound = self.sounds.get(name)
        if sound is not None:
            sound.play()


def _tone(frequency: float, duration: float, volume: float) -> pygame.mixer.Sound:
    sample_rate = 22050
    frames = int(sample_rate * duration)
    samples = array("h")
    for i in range(frames):
        t = i / sample_rate
        envelope = 1.0 - i / frames
        wave = math.sin(2 * math.pi * frequency * t)
        samples.append(int(32767 * volume * envelope * wave))
    return pygame.mixer.Sound(buffer=samples)

