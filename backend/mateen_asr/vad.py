"""Voice activity detection.

Primary: Silero VAD v6 (ONNX), which ships inside the faster-whisper wheel - no download.
Fallback: adaptive energy detector (used when onnxruntime/faster-whisper is unavailable).

The detector is incremental: ``feed()`` takes new 16 kHz audio and appends one speech
probability per 32 ms frame.  Silero's state is re-initialized per call, so each call is run
over the new audio plus ~0.5 s of left context and only the probabilities of the new frames
are kept.
"""
from __future__ import annotations

import logging

import numpy as np

FRAME = 512          # samples per frame at 16 kHz = 32 ms
FRAME_SEC = FRAME / 16000
_CONTEXT_FRAMES = 16  # 0.5 s left context

log = logging.getLogger(__name__)


class _Silero:
    def __init__(self) -> None:
        from faster_whisper.vad import get_vad_model  # bundled ONNX model
        self.model = get_vad_model()

    def probs(self, audio: np.ndarray) -> np.ndarray:
        out = self.model(audio)  # shape (frames, 1) or (frames,)
        return np.asarray(out, dtype=np.float32).reshape(-1)


class _Energy:
    """Fallback: speech probability from frame RMS relative to an adaptive noise floor."""

    def __init__(self) -> None:
        self.floor = 1e-3

    def probs(self, audio: np.ndarray) -> np.ndarray:
        fr = audio.reshape(-1, FRAME)
        rms = np.sqrt((fr ** 2).mean(axis=1) + 1e-12)
        out = np.empty(len(rms), dtype=np.float32)
        for i, r in enumerate(rms):
            if r < self.floor * 2:
                self.floor = 0.95 * self.floor + 0.05 * r
            snr = r / max(self.floor, 1e-5)
            out[i] = float(np.clip((snr - 2.0) / 6.0, 0.0, 1.0))
        return out


class StreamingVAD:
    def __init__(self, threshold: float = 0.5, prefer_silero: bool = True) -> None:
        self.threshold = threshold
        self.backend_name = "energy"
        self._impl: _Silero | _Energy | None = None
        if prefer_silero:
            try:
                self._impl = _Silero()
                self.backend_name = "silero_v6"
            except Exception as e:  # pragma: no cover - depends on environment
                log.warning("Silero VAD unavailable (%s); using energy VAD", e)
        if self._impl is None:
            self._impl = _Energy()
        self.probs: list[float] = []
        self._pending = np.zeros(0, dtype=np.float32)
        self._history = np.zeros(0, dtype=np.float32)

    def feed(self, audio: np.ndarray) -> None:
        a = np.concatenate([self._pending, audio.astype(np.float32, copy=False)])
        n = (len(a) // FRAME) * FRAME
        self._pending = a[n:]
        if n == 0:
            return
        new = a[:n]
        ctx = self._history[-_CONTEXT_FRAMES * FRAME:]
        assert self._impl is not None
        p = self._impl.probs(np.concatenate([ctx, new]))
        self.probs.extend(p[len(ctx) // FRAME:].tolist())
        self._history = np.concatenate([ctx, new])[-_CONTEXT_FRAMES * FRAME:]

    # time helpers (seconds since stream start)
    @property
    def duration(self) -> float:
        return len(self.probs) * FRAME_SEC

    def speech_in(self, t0: float, t1: float) -> float:
        """Seconds of speech between t0 and t1."""
        i0 = max(0, int(t0 / FRAME_SEC))
        i1 = min(len(self.probs), int(np.ceil(t1 / FRAME_SEC)))
        if i1 <= i0:
            return 0.0
        return float(np.sum(np.asarray(self.probs[i0:i1]) >= self.threshold)) * FRAME_SEC

    def trailing_silence(self) -> float:
        n = 0
        for p in reversed(self.probs):
            if p >= self.threshold:
                break
            n += 1
        return n * FRAME_SEC

    def is_speaking(self) -> bool:
        return bool(self.probs) and self.probs[-1] >= self.threshold
