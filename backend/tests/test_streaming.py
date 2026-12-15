"""Streaming-layer tests with a deterministic fake engine (NOT real speech recognition).

They verify the bookkeeping that real ASR depends on: no duplicated words from overlapping
windows, no words lost at buffer cuts, partial results never committed early, endpoints.
"""
import numpy as np
from conftest import plain

from mateen_asr.engines.scripted import ScriptedEngine
from mateen_asr.streaming import StreamConfig, StreamingRecognizer
from mateen_asr.vad import FRAME, FRAME_SEC, StreamingVAD
from mateen_core.tracker import CORRECT, INCORRECT, HypWord, RecitationTracker


class ScriptedVAD(StreamingVAD):
    """Speech probability from the script's word intervals (test double)."""

    def __init__(self, timeline):
        super().__init__(prefer_silero=False)
        self.timeline = timeline
        self._t = 0.0

    def feed(self, audio):
        a = np.concatenate([self._pending, audio])
        n = (len(a) // FRAME) * FRAME
        self._pending = a[n:]
        for _ in range(n // FRAME):
            mid = self._t + FRAME_SEC / 2
            self.probs.append(0.9 if any(s - 0.05 <= mid <= e + 0.05 for _, s, e in self.timeline) else 0.05)
            self._t += FRAME_SEC


def make_timeline(words, start=0.3, word_dur=0.45, gap=0.08, pauses=None):
    pauses = pauses or {}
    t = start
    tl = []
    for i, w in enumerate(words):
        tl.append((w, t, t + word_dur))
        t += word_dur + gap + pauses.get(i, 0.0)
    return tl, t + 1.5


def run_stream(timeline, total_sec, cfg=None, chunk=0.1):
    eng = ScriptedEngine(timeline, seed=3)
    rec = StreamingRecognizer(eng, cfg or StreamConfig(), vad=ScriptedVAD(timeline))
    committed, partial_seen = [], []
    n = int(total_sec / chunk)
    for _ in range(n):
        rec.push_audio(np.zeros(int(16000 * chunk), dtype=np.float32))
        if rec.ready():
            u = rec.process()
            committed += u.committed
            partial_seen.append([w.text for w in u.partial])
    committed += rec.finalize().committed
    return rec, eng, committed, partial_seen


def test_no_duplicates_no_drops_continuous_speech():
    words = [f"كلمة{i}" for i in range(60)]          # ~32 s without any pause: forces trimming
    tl, total = make_timeline(words)
    rec, eng, committed, _ = run_stream(tl, total)
    assert [w.text for w in committed] == words
    assert max(t1 - t0 for t0, t1 in eng.calls) <= StreamConfig().hard_max_buffer_sec + 1.0


def test_pauses_trigger_endpoints_and_commit_everything():
    words = [f"ك{i}" for i in range(20)]
    tl, total = make_timeline(words, pauses={6: 1.5, 13: 2.0})
    rec, eng, committed, _ = run_stream(tl, total)
    assert [w.text for w in committed] == words


def test_unstable_tail_is_never_committed():
    words = [f"طويلة{i}" for i in range(15)]
    tl, total = make_timeline(words, word_dur=0.9)
    rec, eng, committed, partial = run_stream(tl, total)
    texts = [w.text for w in committed]
    assert texts == words                    # garbled truncated tails never got committed
    assert any(p for p in partial)           # but partial results were produced (low latency)


def test_word_crossing_trim_boundary_is_kept():
    words = [f"ع{i}" for i in range(40)]
    tl, total = make_timeline(words, word_dur=0.6, gap=0.02)
    cfg = StreamConfig(max_buffer_sec=5.0, hard_max_buffer_sec=9.0)
    rec, eng, committed, _ = run_stream(tl, total, cfg)
    assert [w.text for w in committed] == words


def test_silence_only_produces_nothing():
    rec, eng, committed, _ = run_stream([], 5.0)
    assert committed == [] and eng.calls == []


def test_end_to_end_with_tracker(risala):
    passage = risala.passage()
    spoken = plain(passage).split()
    k = 5
    spoken[k] = "مفصلة"                      # memorization error
    tl, total = make_timeline(spoken, pauses={12: 1.2})
    eng = ScriptedEngine(tl, seed=1)
    rec = StreamingRecognizer(eng, vad=ScriptedVAD(tl))
    tr = RecitationTracker(passage)
    for _ in range(int(total / 0.1)):
        rec.push_audio(np.zeros(1600, dtype=np.float32))
        if rec.ready():
            u = rec.process()
            tr.add_committed([HypWord(w.text, w.norm, w.start, w.end, w.prob) for w in u.committed])
            tr.set_partial([HypWord(w.text, w.norm, w.start, w.end, w.prob, committed=False) for w in u.partial])
            if u.endpoint:
                tr.mark_endpoint()
            snap = tr.snapshot()
            assert all(w["s"] != INCORRECT or w["i"] == k for w in snap["words"])  # no false alerts ever
    u = rec.finalize()
    tr.add_committed([HypWord(w.text, w.norm, w.start, w.end, w.prob) for w in u.committed])
    tr.finalize()
    states = [w["s"] for w in tr.snapshot()["words"]]
    assert states[k] == INCORRECT
    assert all(s == CORRECT for i, s in enumerate(states) if i != k)


def test_engine_interface_receives_audio_only():
    """Anti-hallucination rule: the engine API has no way to receive the reference text."""
    import inspect

    from mateen_asr.engines.faster_whisper_engine import FasterWhisperEngine
    sig = inspect.signature(FasterWhisperEngine.transcribe)
    assert list(sig.parameters) == ["self", "audio"]
    src = inspect.getsource(FasterWhisperEngine.transcribe)
    assert "initial_prompt=None" in src and "hotwords=None" in src
    assert "condition_on_previous_text=False" in src


def test_silero_vad_loads_and_rejects_silence():
    vad = StreamingVAD()
    vad.feed(np.zeros(16000 * 2, dtype=np.float32))
    assert vad.speech_in(0, 2.0) == 0.0
    assert vad.trailing_silence() >= 1.9
    assert vad.backend_name in ("silero_v6", "energy")


def test_cuda_inference_failure_at_warm_up_falls_back_to_cpu(monkeypatch):
    """Regression: a missing cuBLAS/cuDNN DLL only fails on the first decode. The engine must
    detect it at start-up (warm-up decode) and fall back to CPU instead of failing mid-recitation."""
    import faster_whisper

    from mateen_asr.engines import faster_whisper_engine as fwe

    created = []

    class FakeModel:
        def __init__(self, name, device, compute_type, **kw):
            self.device, self.compute_type = device, compute_type
            created.append(device)

        def transcribe(self, audio, **kw):
            assert "initial_prompt" not in kw and "hotwords" not in kw  # warm-up is audio-only too
            if self.device == "cuda":
                raise RuntimeError("Library cublas64_12.dll is not found or cannot be loaded")
            return iter(()), None

    monkeypatch.setattr(faster_whisper, "WhisperModel", FakeModel)
    eng = fwe.FasterWhisperEngine(fwe.FasterWhisperConfig(device="cuda", compute_type="int8_float16"))
    assert created == ["cuda", "cpu"]
    assert eng.info.device == "cpu/int8"
