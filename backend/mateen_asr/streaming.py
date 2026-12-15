"""Low-latency recognition on top of an offline engine (pseudo-streaming).

This is NOT native streaming ASR.  Whisper-family models decode a whole window at once, so we:

1. keep a rolling audio buffer that starts at the end of the last *committed* word;
2. every ``step_sec`` of new audio (if the VAD saw speech) re-transcribe the whole buffer;
3. commit the longest prefix on which the last two hypotheses agree (LocalAgreement-2,
   as in Macháček et al. 2023, "Turning Whisper into Real-Time Transcription System");
   the rest is reported as *partial* and may still change;
   - except words ending within ``unstable_tail_sec`` of the live audio edge: two passes can
     agree on the same truncated fragment of a word that is still being spoken;
4. on an endpoint (VAD silence >= ``endpoint_silence_sec`` after speech) commit everything;
5. trim the buffer at the last committed word so the window never grows unbounded.

Duplicates at window boundaries are prevented twice: by time (words ending before the last
committed end are dropped) and by text (an n-gram overlap between the end of the committed
words and the start of the new hypothesis is removed).  A word crossing a trim boundary is
never discarded: the buffer is cut at the *end of the last committed word* (minus a small
guard), so an uncommitted word is always fully inside the next window.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np

from mateen_core.normalize import normalize_word

from .audio import SAMPLE_RATE
from .engines.base import ASREngine, EngineWord
from .vad import StreamingVAD


@dataclass
class StreamConfig:
    step_sec: float = 0.6             # min new audio between re-transcriptions
    endpoint_silence_sec: float = 0.8 # silence after speech that ends an utterance
    min_speech_sec: float = 0.2       # ignore buffers with less speech than this
    max_buffer_sec: float = 14.0      # trim at last commit when longer
    hard_max_buffer_sec: float = 26.0 # force-commit if still longer (Whisper window is 30 s)
    trim_guard_sec: float = 0.08      # cut slightly before the committed word end
    unstable_tail_sec: float = 0.25   # never commit a word ending this close to the live edge
    dedup_time_tol: float = 0.12
    vad_threshold: float = 0.5


@dataclass
class TimedWord:
    text: str
    norm: str
    start: float      # absolute seconds since stream start
    end: float
    prob: float


@dataclass
class StreamUpdate:
    committed: list[TimedWord] = field(default_factory=list)
    partial: list[TimedWord] = field(default_factory=list)
    endpoint: bool = False
    transcribed: bool = False
    debug: dict = field(default_factory=dict)


def _lcp(a: list[TimedWord], b: list[TimedWord]) -> int:
    n = 0
    for x, y in zip(a, b, strict=False):
        if x.norm != y.norm:
            break
        n += 1
    return n


class StreamingRecognizer:
    def __init__(self, engine: ASREngine, cfg: StreamConfig | None = None, vad: StreamingVAD | None = None) -> None:
        self.engine = engine
        self.cfg = cfg or StreamConfig()
        self.vad = vad or StreamingVAD(self.cfg.vad_threshold)
        self.buffer = np.zeros(0, dtype=np.float32)
        self.buf_t0 = 0.0
        self.total_samples = 0
        self.committed: list[TimedWord] = []
        self.last_committed_end = 0.0
        self.prev_hyp: list[TimedWord] = []
        self.samples_at_last_process = 0
        self.had_speech_since_commit = False
        self.last_infer_ms: float | None = None

    # ---------------------------------------------------------------- input
    @property
    def now(self) -> float:
        return self.total_samples / SAMPLE_RATE

    def push_audio(self, audio: np.ndarray) -> None:
        if audio.size == 0:
            return
        self.buffer = np.concatenate([self.buffer, audio.astype(np.float32, copy=False)])
        self.total_samples += audio.size
        self.vad.feed(audio)

    def ready(self) -> bool:
        new = (self.total_samples - self.samples_at_last_process) / SAMPLE_RATE
        if new >= self.cfg.step_sec:
            return True
        # react quickly to an endpoint even if less than step_sec of new audio arrived
        return self.had_uncommitted() and self.vad.trailing_silence() >= self.cfg.endpoint_silence_sec \
            and new > 0.05

    def had_uncommitted(self) -> bool:
        return bool(self.prev_hyp) or self.had_speech_since_commit

    # ----------------------------------------------------------- processing
    def _to_timed(self, words: list[EngineWord]) -> list[TimedWord]:
        out = []
        for w in words:
            n = normalize_word(w.text)
            if not n:
                continue
            out.append(TimedWord(w.text, n, self.buf_t0 + w.start, self.buf_t0 + w.end, w.prob))
        return out

    def _dedup(self, hyp: list[TimedWord]) -> list[TimedWord]:
        tol = self.cfg.dedup_time_tol
        hyp = [w for w in hyp if w.end > self.last_committed_end + tol or w.start >= self.last_committed_end - 0.01]
        if self.committed and hyp:
            for k in range(min(4, len(self.committed), len(hyp)), 0, -1):
                tail = [w.norm for w in self.committed[-k:]]
                head = [w.norm for w in hyp[:k]]
                if tail == head and hyp[0].start < self.last_committed_end + 0.6:
                    hyp = hyp[k:]
                    break
        return hyp

    def _commit(self, words: list[TimedWord]) -> None:
        if not words:
            return
        self.committed.extend(words)
        self.last_committed_end = max(self.last_committed_end, words[-1].end)
        self.had_speech_since_commit = False

    def _trim_to(self, t: float) -> None:
        t = max(self.buf_t0, min(t, self.now))
        cut = int(round((t - self.buf_t0) * SAMPLE_RATE))
        if cut > 0:
            self.buffer = self.buffer[cut:]
            self.buf_t0 += cut / SAMPLE_RATE

    def process(self, force_final: bool = False) -> StreamUpdate:
        cfg = self.cfg
        self.samples_at_last_process = self.total_samples
        upd = StreamUpdate()
        speech = self.vad.speech_in(max(self.buf_t0, self.last_committed_end), self.now)
        if speech >= cfg.min_speech_sec:
            self.had_speech_since_commit = True
        trailing = self.vad.trailing_silence()
        upd.debug = {"buffer_sec": round(self.buffer.size / SAMPLE_RATE, 2), "speech_sec": round(speech, 2),
                     "trailing_silence": round(trailing, 2), "vad": self.vad.backend_name}

        if speech < cfg.min_speech_sec and not self.prev_hyp:
            # nothing to recognize: keep only a short tail so memory stays bounded
            if self.buffer.size > 2 * SAMPLE_RATE:
                self._trim_to(self.now - 1.0)
            upd.endpoint = trailing >= cfg.endpoint_silence_sec
            return upd

        if hasattr(self.engine, "set_window_offset"):  # test seam (ScriptedEngine only)
            self.engine.set_window_offset(self.buf_t0)
        t = time.perf_counter()
        words = self.engine.transcribe(self.buffer)
        self.last_infer_ms = (time.perf_counter() - t) * 1000
        upd.transcribed = True
        upd.debug["infer_ms"] = round(self.last_infer_ms, 1)
        hyp = self._dedup(self._to_timed(words))
        upd.debug["raw_hyp"] = " ".join(w.text for w in hyp)

        endpoint = force_final or (trailing >= cfg.endpoint_silence_sec and self.had_uncommitted())
        if endpoint:
            self._commit(hyp)
            upd.committed = hyp
            self.prev_hyp = []
            upd.endpoint = True
            end_t = self.last_committed_end if hyp else self.now - trailing
            self._trim_to(max(end_t, self.now - trailing) - cfg.trim_guard_sec)
            self.had_speech_since_commit = False
            return upd

        n = _lcp(self.prev_hyp, hyp)
        # a word that touches the end of the audio may still be in progress: two passes can
        # agree on the same truncated fragment, so it is only committed once audio follows it
        edge = self.now - cfg.unstable_tail_sec
        while n > 0 and hyp[n - 1].end > edge:
            n -= 1
        commit = hyp[:n]
        self._commit(commit)
        upd.committed = commit
        self.prev_hyp = hyp[n:]
        upd.partial = list(self.prev_hyp)

        buf_len = self.buffer.size / SAMPLE_RATE
        if buf_len > cfg.max_buffer_sec and self.last_committed_end > self.buf_t0 + 1.0:
            self._trim_to(self.last_committed_end - cfg.trim_guard_sec)
            # partial words before the cut can no longer be re-recognized: keep them pending
            self.prev_hyp = [w for w in self.prev_hyp if w.end > self.buf_t0]
        elif buf_len > cfg.hard_max_buffer_sec:
            # no agreement for a long time: commit what we have rather than lose it
            self._commit(self.prev_hyp)
            upd.committed = commit + self.prev_hyp
            self.prev_hyp = []
            upd.partial = []
            self._trim_to(self.last_committed_end - cfg.trim_guard_sec)
        return upd

    def finalize(self) -> StreamUpdate:
        return self.process(force_final=True)
