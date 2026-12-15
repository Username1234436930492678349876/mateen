"""Deterministic fake engine for automated tests of the STREAMING layer.  Not speech recognition.

The test supplies a timeline of words (what a speaker said, with times).  ``transcribe``
returns the words that fall inside the audio window it is given, imitating two real Whisper
behaviours that the streaming logic must survive:

* the last word that is still being spoken is returned truncated/garbled (unstable tail);
* timestamps jitter slightly between calls.

The window position is passed through ``set_window_offset``, an optional hook that the
streaming layer calls only if the engine defines it.  Real engines do not define it.
"""
from __future__ import annotations

import random

import numpy as np

from .base import EngineInfo, EngineWord


class ScriptedEngine:
    def __init__(self, timeline: list[tuple[str, float, float]], seed: int = 0,
                 garble_tail: bool = True, jitter: float = 0.03) -> None:
        self.timeline = timeline
        self.rng = random.Random(seed)
        self.garble_tail = garble_tail
        self.jitter = jitter
        self.offset = 0.0
        self.calls: list[tuple[float, float]] = []
        self.info = EngineInfo(name="scripted", model="test", device="none", streaming="pseudo",
                               provides_confidence=True, provides_word_timestamps=True,
                               notes="TEST DOUBLE - not a speech recognizer")

    def set_window_offset(self, t0: float) -> None:
        self.offset = t0

    def transcribe(self, audio: np.ndarray) -> list[EngineWord]:
        t0 = self.offset
        t1 = t0 + audio.size / 16000
        self.calls.append((t0, t1))
        out: list[EngineWord] = []
        for text, s, e in self.timeline:
            if e <= t0 + 0.02 or s >= t1:
                continue
            j = self.rng.uniform(-self.jitter, self.jitter)
            if e > t1:  # still being spoken at the end of the window
                if self.garble_tail and (t1 - s) < 0.8 * (e - s):
                    out.append(EngineWord(text[: max(1, len(text) // 2)], s - t0 + j, t1 - t0, 0.3))
                continue
            if s < t0:  # word started before the window (cut audio) - real ASR may drop or mangle it
                if (e - t0) < 0.5 * (e - s):
                    continue
            out.append(EngineWord(text, max(0.0, s - t0 + j), e - t0 + j, 0.95))
        return out
