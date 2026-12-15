"""A live recitation session: audio in -> streaming ASR -> alignment tracker -> UI updates.

Threading model: the WebSocket coroutine only *queues* audio and commands.  Everything that
touches the recognizer or tracker runs in ``work()``, which the server executes on a single
inference thread (one GPU, one model).  This keeps the event loop responsive while a model
call is in flight and avoids data races.
"""
from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from mateen_asr.audio import SAMPLE_RATE, pcm16_to_float32, resample, write_wav
from mateen_asr.engines.base import ASREngine
from mateen_asr.streaming import StreamConfig, StreamingRecognizer, StreamUpdate, TimedWord
from mateen_core.matn import Matn, Word
from mateen_core.tracker import HypWord, RecitationTracker, TrackerConfig, hyp_words_from_text, join_proclitics

_PROCLITICS = {"و", "ف", "ب", "ل", "ك"}


@dataclass
class SessionSettings:
    strict: bool = False
    confirm_words: int = 2
    retain_audio: bool = False      # off by default (privacy)
    debug: bool = False
    endpoint_silence_sec: float = 0.8

    @classmethod
    def from_dict(cls, d: dict[str, Any] | None) -> SessionSettings:
        d = d or {}
        s = cls()
        for k in ("strict", "retain_audio", "debug"):
            if k in d:
                setattr(s, k, bool(d[k]))
        if "confirm_words" in d:
            s.confirm_words = max(0, min(6, int(d["confirm_words"])))
        if "endpoint_silence_sec" in d:
            s.endpoint_silence_sec = max(0.3, min(3.0, float(d["endpoint_silence_sec"])))
        return s


@dataclass
class _Inbox:
    lock: threading.Lock = field(default_factory=threading.Lock)
    audio: list[np.ndarray] = field(default_factory=list)
    commands: list[tuple[str, Any]] = field(default_factory=list)


class RecitationSession:
    def __init__(self, matn: Matn, passage: list[Word], engine: ASREngine, settings: SessionSettings,
                 audio_dir: Path | None = None, input_rate: int = SAMPLE_RATE) -> None:
        self.id = uuid.uuid4().hex[:12]
        self.matn = matn
        self.passage = passage
        self.engine = engine
        self.settings = settings
        self.input_rate = input_rate
        self.audio_dir = audio_dir
        self._inbox = _Inbox()
        self._sent: dict[int, tuple] = {}
        self.seq = 0
        self.paused = False
        self.finished = False
        self._held: list[HypWord] = []   # trailing lone proclitic waiting for its word
        self._audio_keep: list[np.ndarray] = []
        self.debug_log: list[dict[str, Any]] = []
        self.simulated_input = False
        self._new_session_state()

    def _new_session_state(self) -> None:
        self.recognizer = StreamingRecognizer(self.engine, StreamConfig(
            endpoint_silence_sec=self.settings.endpoint_silence_sec))
        self.tracker = RecitationTracker(self.passage, TrackerConfig(
            strict=self.settings.strict, confirm_words=self.settings.confirm_words))
        self._sent = {}
        self._held = []
        self._audio_keep = []
        self.debug_log = []
        self.started_wall = time.time()
        self._pause_started: float | None = None

    # ------------------------------------------------- called from the event loop
    def queue_audio(self, data: bytes) -> None:
        if self.paused or self.finished:
            return
        a = pcm16_to_float32(data)
        if self.input_rate != SAMPLE_RATE:
            a = resample(a, self.input_rate, SAMPLE_RATE)
        with self._inbox.lock:
            self._inbox.audio.append(a)

    def queue_command(self, name: str, arg: Any = None) -> None:
        with self._inbox.lock:
            self._inbox.commands.append((name, arg))

    # ------------------------------------------------- inference thread only
    def work(self) -> list[dict[str, Any]]:
        """Drain the inbox, run recognition if due, return messages for the client."""
        with self._inbox.lock:
            audio, self._inbox.audio = self._inbox.audio, []
            cmds, self._inbox.commands = self._inbox.commands, []
        out: list[dict[str, Any]] = []
        for a in audio:
            if self.settings.retain_audio:
                self._audio_keep.append(a)
            self.recognizer.push_audio(a)
        for name, arg in cmds:
            out.extend(self._command(name, arg))
        if self.finished or self.paused:
            return out
        if self.recognizer.ready():
            upd = self.recognizer.process()
            msg = self._apply(upd)
            if msg:
                out.append(msg)
        return out

    def _to_hyp(self, words: list[TimedWord], committed: bool) -> list[HypWord]:
        return [HypWord(text=w.text, norm=w.norm, start=w.start, end=w.end, prob=w.prob, committed=committed)
                for w in words]

    def _apply(self, upd: StreamUpdate, force: bool = False) -> dict[str, Any] | None:
        committed = self._held + self._to_hyp(upd.committed, True)
        self._held = []
        if committed and committed[-1].norm in _PROCLITICS and not upd.endpoint:
            self._held = [committed.pop()]
        committed = join_proclitics(committed)
        partial = join_proclitics(self._held + self._to_hyp(upd.partial, False))
        if not (committed or upd.transcribed or upd.endpoint or force):
            return None
        self.tracker.add_committed(committed)
        self.tracker.set_partial(partial)
        if upd.endpoint:
            self.tracker.mark_endpoint()
        if self.settings.debug and (upd.transcribed or committed):
            self.debug_log.append({"t": round(self.recognizer.now, 2), "committed": [w.text for w in committed],
                                   "partial": [w.text for w in partial], "endpoint": upd.endpoint, **upd.debug})
            self.debug_log = self.debug_log[-200:]
        return self._update_message(upd.debug)

    def _update_message(self, stream_debug: dict | None = None, full: bool = False) -> dict[str, Any]:
        snap = self.tracker.snapshot()
        changed = []
        for w in snap["words"]:
            key = (w["s"], w["p"], w.get("heard"), w.get("err"), w.get("unc"))
            if full or self._sent.get(w["i"]) != key:
                changed.append(w)
                self._sent[w["i"]] = key
        self.seq += 1
        msg: dict[str, Any] = {
            "type": "update", "seq": self.seq, "full": full, "words": changed,
            "counts": snap["counts"], "progress": snap["progress"], "frontier": snap["frontier"],
            "alerts": snap["new_alerts"], "endpoint": snap["endpoint"],
            "events": snap["events"][-20:],
            "asr": snap["asr"],
            "vad": {"speaking": self.recognizer.vad.is_speaking(),
                    "silence": round(self.recognizer.vad.trailing_silence(), 2)},
            "latency": {"infer_ms": self.recognizer.last_infer_ms,
                        "audio_sec": round(self.recognizer.now, 2)},
        }
        if self.settings.debug:
            msg["debug"] = {"stream": stream_debug or {}, "ops": snap["ops"][-120:],
                            "log": self.debug_log[-15:], "engine": self.engine.info.__dict__,
                            "simulated_input": self.simulated_input}
        return msg

    def _command(self, name: str, arg: Any) -> list[dict[str, Any]]:
        if name == "pause" and not self.paused:
            self.paused = True
            self._pause_started = time.time()
            upd = self.recognizer.finalize()     # commit what was said before pausing
            m = self._apply(upd, force=True)
            return [m, {"type": "status", "state": "paused"}] if m else [{"type": "status", "state": "paused"}]
        if name == "resume" and self.paused:
            self.paused = False
            if self._pause_started:
                self.tracker.paused_total += time.time() - self._pause_started
            self._pause_started = None
            return [{"type": "status", "state": "listening"}]
        if name == "hint":
            i = self.tracker.hint()
            m = self._update_message()
            m["hint"] = None if i is None else {"i": i, "display": self.passage[i].display}
            return [m]
        if name == "reveal":
            self.tracker.reveal_all()
            return [self._update_message()]
        if name == "restart":
            self._new_session_state()
            return [{"type": "status", "state": "restarted"}, self._update_message(full=True)]
        if name == "debug_text":
            # SIMULATED recognizer output typed by the developer - clearly flagged everywhere.
            self.simulated_input = True
            words = hyp_words_from_text(str(arg or ""))
            self.tracker.add_committed(words)
            self.tracker.mark_endpoint()
            return [self._update_message({"simulated_text": str(arg)})]
        if name == "stop":
            return [self._finish()]
        return []

    def _finish(self) -> dict[str, Any]:
        if not self.finished:
            upd = self.recognizer.finalize()
            self._apply(upd, force=True)
            self.tracker.finalize()
            self.finished = True
        res = self.tracker.results()
        res["simulated_input"] = self.simulated_input
        res["engine"] = self.engine.info.__dict__
        audio_path = None
        if self.settings.retain_audio and self._audio_keep and self.audio_dir:
            self.audio_dir.mkdir(parents=True, exist_ok=True)
            audio_path = self.audio_dir / f"{self.id}.wav"
            write_wav(audio_path, np.concatenate(self._audio_keep))
        res["audio_file"] = audio_path.name if audio_path else None
        final = self._update_message(full=True)
        return {"type": "results", "session_id": self.id, "results": res, "final": final}

    def finish_sync(self) -> dict[str, Any]:
        return self._finish()
