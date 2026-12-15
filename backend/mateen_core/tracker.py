"""Recitation tracker: turns alignment paths into per-word states, events and results.

Word states (see docs/ALIGNMENT.md):

    hidden          not reached yet
    correct         recited correctly (``provisional`` = only seen in a partial ASR result)
    pending         looks wrong, but not enough evidence yet - shown neutrally, no alert
    incorrect       confirmed substitution or omission
    skipped         part of a large jump the reciter made deliberately (not scored)
    uncertain       mismatch the system cannot judge reliably (low ASR confidence / near miss)
    hinted          revealed by a hint or "reveal" - never counted as memorized
    self_corrected  first attempt wrong, a later attempt correct

The tracker never talks to the speech recognizer.  It receives recognized words (committed =
stable, partial = may still change) and re-derives everything from the aligner's best path.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

from rapidfuzz.distance import Levenshtein

from .align import AlignConfig, HypToken, IncrementalAligner, Op, match_quality
from .matn import Word
from .normalize import STRICT_FILLERS, is_filler, merge_proclitics, normalize_word

HIDDEN = "hidden"
CORRECT = "correct"
PENDING = "pending"
INCORRECT = "incorrect"
SKIPPED = "skipped"
UNCERTAIN = "uncertain"
HINTED = "hinted"
SELF_CORRECTED = "self_corrected"
ALL_STATES = (HIDDEN, CORRECT, PENDING, INCORRECT, SKIPPED, UNCERTAIN, HINTED, SELF_CORRECTED)


@dataclass
class TrackerConfig:
    confirm_words: int = 2        # committed words after an error before it is reported
    skip_passage_min: int = 6     # forward gap of >= this many unrecited words = deliberate skip
    near_miss_sim: float = 0.75   # similarity at/above which a mismatch is a "near miss"
    near_miss_edits: int = 1      # ...or at most this many letter edits (short words)
    conf_low: float = 0.40        # ASR word probability below which mismatches are uncertain
    conf_high: float = 0.85       # near misses need at least this confidence to be errors
    strict: bool = False          # strict: near misses are errors regardless of confidence
    restart_min_back: int = 3     # backward jump of >= this many words = "restart"
    self_correct_sim: float = 0.5 # insertion this similar to the next word = failed attempt


@dataclass
class HypWord:
    text: str                 # raw ASR token (for debug display)
    norm: str
    start: float = 0.0
    end: float = 0.0
    prob: float = 1.0
    committed: bool = True


@dataclass
class Attempt:
    hyp: int
    heard: str
    quality: str      # exact | number | sub
    sim: float
    prob: float
    committed: bool
    edits: int = 99   # Levenshtein distance between normalized forms


def classify_attempt(a: Attempt, cfg: TrackerConfig) -> tuple[str, str | None]:
    """-> (correct|incorrect|uncertain, reason)"""
    if a.quality in ("exact", "number"):
        return CORRECT, None
    near = a.sim >= cfg.near_miss_sim or a.edits <= cfg.near_miss_edits
    if a.prob < cfg.conf_low:
        return UNCERTAIN, "low_asr_confidence"
    if near and not cfg.strict and a.prob < cfg.conf_high:
        return UNCERTAIN, "near_miss"
    return INCORRECT, None


def hyp_words_from_text(text: str, committed: bool = True, prob: float = 1.0) -> list[HypWord]:
    """Debug/testing helper: build hyp words from a plain transcript string."""
    out: list[HypWord] = []
    for raw in text.split():
        n = normalize_word(raw)
        if n and n not in STRICT_FILLERS:
            out.append(HypWord(text=raw, norm=n, prob=prob, committed=committed))
    return join_proclitics(out)


def join_proclitics(words: list[HypWord]) -> list[HypWord]:
    norms = [w.norm for w in words]
    merged = merge_proclitics(norms)
    if len(merged) == len(norms):
        return words
    out: list[HypWord] = []
    i = 0
    while i < len(words):
        w = words[i]
        if len(w.norm) == 1 and w.norm in {"و", "ف", "ب", "ل", "ك"} and i + 1 < len(words):
            nxt = words[i + 1]
            out.append(HypWord(text=f"{w.text} {nxt.text}", norm=w.norm + nxt.norm, start=w.start,
                               end=nxt.end, prob=min(w.prob, nxt.prob),
                               committed=w.committed and nxt.committed))
            i += 2
            continue
        out.append(w)
        i += 1
    return out


class RecitationTracker:
    def __init__(self, words: list[Word], config: TrackerConfig | None = None,
                 align_config: AlignConfig | None = None) -> None:
        if not words:
            raise ValueError("empty passage")
        self.words = words
        self.cfg = config or TrackerConfig()
        self.aligner = IncrementalAligner([w.norm for w in words], align_config)
        self.committed: list[HypWord] = []
        self.partial: list[HypWord] = []
        self.hints: set[int] = set()
        self.revealed_all = False
        self.endpoint = False
        self.finalized = False
        self.alerted: set[int] = set()
        self.vocab = frozenset(w.norm for w in words)
        self.started_at = time.time()
        self.ended_at: float | None = None
        self.paused_total = 0.0
        self._last: dict[str, Any] | None = None

    # ------------------------------------------------------------- input
    def add_committed(self, words: list[HypWord]) -> None:
        words = [w for w in words if w.norm and not is_filler(w.norm, self.vocab)]
        if not words:
            return
        self.committed.extend(words)
        self.aligner.push([HypToken(w.norm, w.prob) for w in words])
        self.endpoint = False

    def set_partial(self, words: list[HypWord]) -> None:
        self.partial = [w for w in words if w.norm and not is_filler(w.norm, self.vocab)]
        if self.partial:
            self.endpoint = False

    def mark_endpoint(self) -> None:
        """The reciter paused (silence) and all audio so far is committed."""
        self.endpoint = True
        self.partial = []

    def hint(self) -> int | None:
        snap = self._last or self.snapshot()
        frontier = snap["frontier"]
        for i in range(frontier + 1, len(self.words)):
            if snap["words"][i]["s"] in (HIDDEN, PENDING, INCORRECT, UNCERTAIN):
                self.hints.add(i)
                return i
        return None

    def reveal_all(self) -> None:
        self.revealed_all = True

    def finalize(self) -> None:
        self.finalized = True
        self.partial = []
        self.ended_at = time.time()

    # ---------------------------------------------------------- derivation
    def _all_hyp(self) -> list[HypWord]:
        return self.committed + self.partial

    def snapshot(self) -> dict[str, Any]:
        cfg = self.cfg
        hyp = self._all_hyp()
        n_comm = len(self.committed)
        partial_tokens = [HypToken(w.norm, w.prob) for w in self.partial]
        ops: list[Op] = self.aligner.decode(partial_tokens)
        N = len(self.words)

        attempts: list[list[Attempt]] = [[] for _ in range(N)]
        omitted: dict[int, int] = {}       # ref index -> hyp index that closed the gap
        skipped: set[int] = set()
        events: list[dict[str, Any]] = []
        frontier = -1
        reached = -1
        pending_ins: list[tuple[int, HypWord]] = []   # insertions since the last match

        def add_attempt(r: int, hidx: int, heard_norm: str) -> None:
            q, sim = match_quality(heard_norm, self.words[r].norm)
            hw = hyp[hidx]
            attempts[r].append(Attempt(hyp=hidx, heard=hw.text, quality=q, sim=sim, prob=hw.prob,
                                       committed=hidx < n_comm,
                                       edits=Levenshtein.distance(heard_norm, self.words[r].norm)))

        for op in ops:
            if op.kind == "merged":
                continue
            hw = hyp[op.hyp]
            if op.kind == "ins":
                pending_ins.append((op.hyp, hw))
                continue
            r = op.ref
            assert r is not None
            heard_norm = hw.norm
            if op.merged_with is not None:
                heard_norm = hyp[op.merged_with].norm + hw.norm
            # jump classification relative to the frontier
            if r > frontier + 1:
                gap = [g for g in range(frontier + 1, r) if not attempts[g] and g not in self.hints]
                if len(range(frontier + 1, r)) >= cfg.skip_passage_min:
                    skipped.update(gap)
                    if gap:
                        events.append({"type": "skip", "from": frontier + 1, "to": r - 1, "hyp": op.hyp,
                                       "committed": op.hyp < n_comm})
                else:
                    for g in gap:
                        omitted[g] = op.hyp
            elif r <= frontier:
                back = frontier - r + 1
                events.append({"type": "restart" if back >= cfg.restart_min_back else "repetition",
                               "from": frontier, "to": r, "hyp": op.hyp, "committed": op.hyp < n_comm})
            # insertions just before this match: either failed attempts at r or genuine additions
            for ih, iw in pending_ins:
                q, sim = match_quality(iw.norm, self.words[r].norm)
                if not attempts[r] and sim >= cfg.self_correct_sim and q == "sub":
                    attempts[r].append(Attempt(hyp=ih, heard=iw.text, quality="sub", sim=sim,
                                               prob=iw.prob, committed=ih < n_comm,
                                               edits=Levenshtein.distance(iw.norm, self.words[r].norm)))
                else:
                    events.append({"type": "insertion", "after": frontier, "heard": iw.text,
                                   "prob": round(iw.prob, 3), "hyp": ih, "committed": ih < n_comm,
                                   "uncertain": iw.prob < cfg.conf_low})
            pending_ins = []
            add_attempt(r, op.hyp, heard_norm)
            if op.ref2 is not None:
                add_attempt(op.ref2, op.hyp, heard_norm)
                r = op.ref2
            frontier = r
            reached = max(reached, r)
        for ih, iw in pending_ins:
            events.append({"type": "insertion", "after": frontier, "heard": iw.text,
                           "prob": round(iw.prob, 3), "hyp": ih, "committed": ih < n_comm,
                           "uncertain": iw.prob < cfg.conf_low})

        def confirmed(hidx: int) -> bool:
            if self.finalized:
                return True
            if hidx >= n_comm:
                return False
            if self.endpoint:
                return True
            return (n_comm - 1 - hidx) >= cfg.confirm_words

        out_words: list[dict[str, Any]] = []
        for i in range(len(self.words)):
            entry: dict[str, Any] = {"i": i, "s": HIDDEN, "p": False}
            at = attempts[i]
            if at:
                entry["n"] = len(at)
                entry["heard"] = at[-1].heard
            if i in self.hints:
                entry["s"] = HINTED
            elif at:
                last = at[-1]
                st, reason = classify_attempt(last, cfg)
                earlier_wrong = any(classify_attempt(a, cfg)[0] != CORRECT for a in at[:-1])
                if st == CORRECT:
                    entry["s"] = SELF_CORRECTED if earlier_wrong else CORRECT
                    entry["p"] = not last.committed
                elif not confirmed(last.hyp):
                    entry["s"] = PENDING
                else:
                    entry["s"] = st
                    if st == INCORRECT:
                        entry["err"] = "substitution"
                    else:
                        entry["unc"] = reason
                    entry["sim"] = round(last.sim, 3)
                    entry["prob"] = round(last.prob, 3)
            elif i in skipped:
                entry["s"] = SKIPPED
                entry["err"] = "skip"
            elif i in omitted:
                entry["s"] = INCORRECT if confirmed(omitted[i]) else PENDING
                entry["err"] = "omission"
            if self.revealed_all and entry["s"] in (HIDDEN, PENDING):
                entry["s"] = HINTED
                entry["revealed"] = True
            out_words.append(entry)

        new_alerts: list[int] = []
        for e in out_words:
            if e["s"] == INCORRECT and e["i"] not in self.alerted:
                self.alerted.add(e["i"])
                new_alerts.append(e["i"])

        counts = {s: 0 for s in ALL_STATES}
        for e in out_words:
            counts[e["s"]] += 1
        snap = {
            "words": out_words,
            "events": events,
            "frontier": frontier,
            "reached": reached,
            "progress": round((reached + 1) / N, 4),
            "counts": counts,
            "new_alerts": new_alerts,
            "endpoint": self.endpoint,
            "finalized": self.finalized,
            "asr": {
                "committed": " ".join(w.text for w in self.committed),
                "partial": " ".join(w.text for w in self.partial),
            },
            "ops": [
                {"h": o.hyp, "k": o.kind, "r": o.ref, "r2": o.ref2, "m": o.merged_with,
                 "heard": hyp[o.hyp].text, "c": o.hyp < n_comm, "q": self._op_quality(o, hyp)} for o in ops
            ],
        }
        self._last = snap
        return snap

    def _op_quality(self, o: Op, hyp: list[HypWord]) -> str | None:
        """Debug label for a single-word "match" op: exact | number | sub (a substitution)."""
        if o.kind != "match" or o.ref is None or o.ref2 is not None or o.merged_with is not None:
            return None
        return match_quality(hyp[o.hyp].norm, self.words[o.ref].norm)[0]

    # ------------------------------------------------------------ results
    def results(self) -> dict[str, Any]:
        snap = self.snapshot()
        words = snap["words"]
        c = snap["counts"]
        subs = sum(1 for w in words if w["s"] == INCORRECT and w.get("err") == "substitution")
        omis = sum(1 for w in words if w["s"] == INCORRECT and w.get("err") == "omission")
        ins_events = [e for e in snap["events"] if e["type"] == "insertion"]
        uncertain_ins = sum(1 for e in ins_events if e.get("uncertain"))
        correct = c[CORRECT]
        sc = c[SELF_CORRECTED]
        unc = c[UNCERTAIN]
        hinted = c[HINTED]
        scored = correct + sc + subs + omis
        N = len(words)
        attempted = N - c[HIDDEN] - c[SKIPPED]
        acc = (correct + sc) / scored if scored else None
        acc_low = (correct + sc) / (scored + unc) if (scored + unc) else None
        acc_high = (correct + sc + unc) / (scored + unc) if (scored + unc) else None
        end = self.ended_at or time.time()
        return {
            "words_total": N,
            "words_attempted": attempted,
            "correct": correct,
            "self_corrected": sc,
            "substitutions": subs,
            "omissions": omis,
            "insertions": len(ins_events),
            "skipped": c[SKIPPED],
            "hints_used": hinted,
            "uncertain_words": unc,
            "uncertain_events": unc + uncertain_ins,
            "repetitions": sum(1 for e in snap["events"] if e["type"] in ("repetition", "restart")),
            "duration_sec": round(max(0.0, end - self.started_at - self.paused_total), 1),
            "coverage": round(attempted / N, 4) if N else 0.0,
            "accuracy": None if acc is None else round(acc, 4),
            "accuracy_range": (None if acc_low is None or acc_high is None
                               else [round(acc_low, 4), round(acc_high, 4)]),
            "accuracy_note": ("Accuracy counts only words the system could judge: correct + "
                              "self-corrected vs. confirmed substitutions/omissions. Uncertain "
                              "words are excluded; the range shows the result if all of them were "
                              "wrong / right. Hinted and skipped words are not scored."),
            "mistakes": [
                {"i": w["i"], "word_id": self.words[w["i"]].id, "expected": self.words[w["i"]].display,
                 "heard": w.get("heard"), "state": w["s"], "type": w.get("err") or w.get("unc")}
                for w in words if w["s"] in (INCORRECT, UNCERTAIN, SELF_CORRECTED, HINTED)
            ],
        }
