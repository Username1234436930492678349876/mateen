"""Speech-recognition engine interface.

DESIGN RULE (anti-hallucination): an engine receives audio only.  There is deliberately no
parameter through which the reference text, the expected passage or any hint about what the
user *should* say can reach the recognizer.  Comparison with the reference happens later, in
mateen_core.align, on the recognizer's independent output.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import numpy as np


@dataclass
class EngineWord:
    text: str
    start: float      # seconds, relative to the start of the audio passed to transcribe()
    end: float
    prob: float = 1.0  # engine confidence in [0,1]; 1.0 if the engine does not provide one


@dataclass
class EngineInfo:
    name: str
    model: str
    device: str
    streaming: str     # "pseudo" (re-transcribes a growing buffer) or "native"
    provides_confidence: bool
    provides_word_timestamps: bool
    notes: str = ""


class ASREngine(Protocol):
    info: EngineInfo

    def transcribe(self, audio: np.ndarray) -> list[EngineWord]:
        """Transcribe 16 kHz mono float32 audio.  Must not mutate the input."""
        ...
