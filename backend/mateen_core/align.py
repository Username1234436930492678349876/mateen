"""Incremental recitation-to-reference alignment.

Model
-----
The reciter walks through the reference passage.  At every recognized word they either

* say the next reference word (correctly or not)              -> advance, cost = match cost
* say a later word, leaving words out                         -> forward jump (omission / skip)
* go back and say an earlier word again                       -> backward jump (repeat, restart,
                                                                 self-correction)
* say something that is not in the passage at that point      -> insertion

This is decoded with a Viterbi search over "frontier" states (s = index of the last reference
word that was matched, +1; s = 0 means "nothing matched yet").  Jump costs are concave:
linear in distance for short jumps and capped for long ones, so "skip a whole paragraph and
resume later" is representable without making every single omission cheap.

Each new *committed* (stable) ASR word adds one DP column in O(N) numpy operations.  Partial
(tentative) words are decoded on a temporary copy and never stored, so partial-transcript
revisions can never corrupt the stored state.  Backpointers are kept for a fixed-lag window
(``max_columns``); older decisions are frozen.

Because the best path is re-derived after every update, earlier decisions can still change
when later evidence arrives (e.g. "that was a repetition, not a substitution").  The session
layer only *reports* an error once enough subsequent words confirm it.

The ASR text and the reference are only compared here - the reference is never given to the
speech recognizer.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from rapidfuzz import process
from rapidfuzz.distance import Levenshtein

from .normalize import number_equivalent

BIG = 1e9

KIND_NONE = 0
KIND_MATCH = 1
KIND_INS = 2
KIND_REF_MERGE = 3   # one hyp word == two reference words written together
KIND_HYP_MERGE = 4   # two hyp words == one reference word written apart


@dataclass
class AlignConfig:
    ins_cost: float = 1.0
    omit_cost: float = 1.0          # per omitted word (short forward gaps)
    jump_fwd_cap: float = 3.5       # a forward jump never costs more than this
    back_base: float = 0.55         # cost of going back (repeat / restart)
    back_per_word: float = 0.04
    back_cap: float = 1.6
    sub_base: float = 0.30          # substitution cost = sub_base + sub_scale * (1 - similarity)
    sub_scale: float = 0.90
    number_cost: float = 0.05       # ASR digit "5" vs reference "خمسة"
    merge_penalty: float = 0.05
    merge_min_sim: float = 0.85     # merges are considered only when the joined form is this close
    low_conf_ins_discount: float = 0.5  # low-confidence ASR words are cheaper to treat as insertions
    max_columns: int = 400          # fixed-lag backpointer window (committed words)


@dataclass
class HypToken:
    """A recognized word as seen by the aligner."""
    norm: str
    prob: float = 1.0


@dataclass
class Op:
    hyp: int                 # global index of the hyp word (committed + partial sequence)
    kind: str                # "match" | "ins" | "merged"  ("merged" = absorbed into next hyp word)
    ref: int | None = None   # reference index (passage-local)
    ref2: int | None = None  # second reference word for a ref-merge
    merged_with: int | None = None  # hyp index of the other half of a hyp-merge


def match_quality(h: str, r: str) -> tuple[str, float]:
    """('exact' | 'number' | 'sub', similarity in [0,1]) for normalized strings."""
    if h == r:
        return "exact", 1.0
    if number_equivalent(h, r):
        return "number", 1.0
    return "sub", float(Levenshtein.normalized_similarity(h, r))


def _prefix_argmin(v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    m = np.minimum.accumulate(v)
    idx = np.arange(len(v))
    arg = np.maximum.accumulate(np.where(v == m, idx, 0))
    return m, arg


def _suffix_argmin(v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    m_rev, arg_rev = _prefix_argmin(v[::-1])
    return m_rev[::-1], (len(v) - 1 - arg_rev)[::-1]


class IncrementalAligner:
    def __init__(self, ref_norms: list[str], config: AlignConfig | None = None) -> None:
        if not ref_norms:
            raise ValueError("empty reference")
        self.cfg = config or AlignConfig()
        self.ref = list(ref_norms)
        self.N = len(self.ref)
        self._ref_arr = np.array(self.ref, dtype=object)
        self._ref_pairs = [""] + [self.ref[i - 1] + self.ref[i] for i in range(1, self.N)]
        # Per-instance memo tables.  (functools.lru_cache on methods would keep every aligner -
        # one per recitation session - alive in a process-wide cache.)
        self._sim_cache: dict[str, np.ndarray] = {}
        self._pair_sim_cache: dict[str, np.ndarray] = {}
        self.reset()

    # ------------------------------------------------------------------ state
    def reset(self) -> None:
        cost0 = np.full(self.N + 1, BIG)
        cost0[0] = 0.0
        self.cost = cost0
        self.cost_prev: np.ndarray | None = None   # cost before the last committed word
        self.hyp: list[HypToken] = []
        self.cols: list[tuple[np.ndarray, np.ndarray]] = []  # retained backpointer columns
        self.col_offset = 0                                   # global hyp index of cols[0]
        self.frozen_ops: list[Op] = []
        self.frozen_state = 0   # frontier state at the start of the retained window

    # ------------------------------------------------------------- match costs
    _MEMO_LIMIT = 4096

    def _sim_row(self, h: str) -> np.ndarray:
        row = self._sim_cache.get(h)
        if row is None:
            row = process.cdist([h], self.ref, scorer=Levenshtein.normalized_similarity,
                                dtype=np.float32, workers=1)[0].astype(np.float64)
            if len(self._sim_cache) >= self._MEMO_LIMIT:
                self._sim_cache.clear()
            self._sim_cache[h] = row
        return row

    def _pair_sim_row(self, h: str) -> np.ndarray:
        row = self._pair_sim_cache.get(h)
        if row is None:
            row = process.cdist([h], self._ref_pairs, scorer=Levenshtein.normalized_similarity,
                                dtype=np.float32, workers=1)[0].astype(np.float64)
            row[0] = 0.0
            if len(self._pair_sim_cache) >= self._MEMO_LIMIT:
                self._pair_sim_cache.clear()
            self._pair_sim_cache[h] = row
        return row

    def match_costs(self, h: str) -> np.ndarray:
        c = self.cfg
        sim = self._sim_row(h)
        cost = c.sub_base + c.sub_scale * (1.0 - sim)
        cost = np.where(self._ref_arr == h, 0.0, cost)
        if h.isdigit():
            mask = np.array([number_equivalent(h, r) for r in self.ref])
            cost = np.where(mask, c.number_cost, cost)
        return cost

    def _merge_costs(self, sim: np.ndarray) -> np.ndarray:
        c = self.cfg
        return np.where(sim >= c.merge_min_sim, c.merge_penalty + c.sub_scale * (1.0 - sim), BIG)

    # ------------------------------------------------------------ transitions
    def _jump(self, P: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Best cost/source for reaching each state s>=1 (aligning to ref s-1) from P."""
        c = self.cfg
        n1 = self.N + 1
        s = np.arange(n1)
        best = np.full(n1, BIG)
        src = np.zeros(n1, dtype=np.int32)

        # advance by one: from s-1
        adv = np.full(n1, BIG)
        adv[1:] = P[:-1]
        best, src = adv.copy(), np.maximum(s - 1, 0).astype(np.int32)

        # forward jump with k>=1 omitted words: from j <= s-2
        if n1 > 2:
            V = P - c.omit_cost * s
            cmin, carg = _prefix_argmin(V)
            fwd = np.full(n1, BIG)
            fsrc = np.zeros(n1, dtype=np.int32)
            fwd[2:] = c.omit_cost * (s[2:] - 1) + cmin[:-2]
            fsrc[2:] = carg[:-2]
            pmin, parg = _prefix_argmin(P)
            cap = np.full(n1, BIG)
            csrc = np.zeros(n1, dtype=np.int32)
            cap[2:] = pmin[:-2] + c.jump_fwd_cap
            csrc[2:] = parg[:-2]
            use = cap < fwd
            fwd = np.where(use, cap, fwd)
            fsrc = np.where(use, csrc, fsrc)
            better = fwd < best
            best = np.where(better, fwd, best)
            src = np.where(better, fsrc, src)

        # backward jump / stay: from j >= s (frontier p = j-1 >= r = s-1)
        W = P + c.back_per_word * s
        smin, sarg = _suffix_argmin(W)
        bwd = c.back_base - c.back_per_word * s + smin
        qmin, qarg = _suffix_argmin(P)
        bcap = qmin + c.back_cap
        use = bcap < bwd
        bwd = np.where(use, bcap, bwd)
        bsrc = np.where(use, qarg, sarg)
        bwd[0] = BIG
        better = bwd < best
        best = np.where(better, bwd, best)
        src = np.where(better, bsrc, src)
        best[0] = BIG
        return best, src.astype(np.int32)

    def _step(self, P: np.ndarray, P2: np.ndarray | None, tok: HypToken, prev_tok: HypToken | None
              ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        c = self.cfg
        n1 = self.N + 1
        jump, jsrc = self._jump(P)
        mc = self.match_costs(tok.norm)
        new = np.full(n1, BIG)
        new[1:] = jump[1:] + mc
        bp_s = jsrc.copy()
        bp_k = np.full(n1, KIND_MATCH, dtype=np.int8)

        # insertion (stay in the same frontier state)
        ins_c = c.ins_cost * (1.0 - c.low_conf_ins_discount * (1.0 - max(0.0, min(1.0, tok.prob))))
        ins = P + ins_c
        use = ins < new
        new = np.where(use, ins, new)
        bp_s = np.where(use, np.arange(n1), bp_s)
        bp_k = np.where(use, KIND_INS, bp_k)

        # one hyp word == two reference words (advance-only)
        if self.N >= 2:
            m2 = self._merge_costs(self._pair_sim_row(tok.norm))
            rm = np.full(n1, BIG)
            rm[2:] = P[:-2] + m2[1:]
            use = rm < new
            if use.any():
                new = np.where(use, rm, new)
                bp_s = np.where(use, np.arange(n1) - 2, bp_s)
                bp_k = np.where(use, KIND_REF_MERGE, bp_k)

        # two hyp words == one reference word
        if P2 is not None and prev_tok is not None:
            hm_sim = self._sim_row(prev_tok.norm + tok.norm)
            hm_c = self._merge_costs(hm_sim)
            if (hm_c < BIG).any():
                j2, j2src = self._jump(P2)
                hm = np.full(n1, BIG)
                hm[1:] = j2[1:] + hm_c
                use = hm < new
                if use.any():
                    new = np.where(use, hm, new)
                    bp_s = np.where(use, j2src, bp_s)
                    bp_k = np.where(use, KIND_HYP_MERGE, bp_k)

        new[0] = ins[0]
        bp_s[0] = 0
        bp_k[0] = KIND_INS
        # keep numbers bounded to avoid float drift over very long sessions
        m = new.min()
        if m > 1e6:
            new = new - m
        return new, bp_s.astype(np.int32), bp_k.astype(np.int8)

    # ----------------------------------------------------------------- public
    def push(self, tokens: list[HypToken]) -> None:
        """Append committed (stable) hypothesis words."""
        for tok in tokens:
            prev_tok = self.hyp[-1] if self.hyp else None
            new, bs, bk = self._step(self.cost, self.cost_prev, tok, prev_tok)
            self.cost_prev, self.cost = self.cost, new
            self.hyp.append(tok)
            self.cols.append((bs, bk))
            if len(self.cols) > self.cfg.max_columns:
                self._freeze(len(self.cols) // 4)

    def _freeze(self, n: int) -> None:
        ops, start_states = self._backtrace(self.cols, self.col_offset, int(np.argmin(self.cost)))
        frozen = [o for o in ops if o.hyp < self.col_offset + n]
        self.frozen_ops.extend(frozen)
        self.frozen_state = start_states.get(self.col_offset + n, self.frozen_state)
        self.cols = self.cols[n:]
        self.col_offset += n

    def _backtrace(self, cols: list[tuple[np.ndarray, np.ndarray]], offset: int, s: int
                   ) -> tuple[list[Op], dict[int, int]]:
        ops: list[Op] = []
        state_at: dict[int, int] = {}   # global hyp index -> state *before* that word
        t = len(cols) - 1
        while t >= 0:
            bs, bk = cols[t]
            k = int(bk[s])
            src = int(bs[s])
            g = offset + t
            if k == KIND_HYP_MERGE and t >= 1:
                ops.append(Op(hyp=g, kind="match", ref=s - 1, merged_with=g - 1))
                ops.append(Op(hyp=g - 1, kind="merged", ref=s - 1, merged_with=g))
                state_at[g] = src
                state_at[g - 1] = src
                s = src
                t -= 2
                continue
            if k == KIND_HYP_MERGE:  # boundary of retained window: degrade to a plain match
                k = KIND_MATCH
            if k == KIND_MATCH:
                ops.append(Op(hyp=g, kind="match", ref=s - 1))
            elif k == KIND_REF_MERGE:
                ops.append(Op(hyp=g, kind="match", ref=s - 2, ref2=s - 1))
            else:
                ops.append(Op(hyp=g, kind="ins", ref=s - 1 if s > 0 else None))
            state_at[g] = src
            s = src
            t -= 1
        ops.reverse()
        return ops, state_at

    def decode(self, partial: list[HypToken] | None = None) -> list[Op]:
        """Best alignment of all committed words plus (temporarily) the partial words."""
        cols = list(self.cols)
        P, P2 = self.cost, self.cost_prev
        prev_tok = self.hyp[-1] if self.hyp else None
        for tok in partial or []:
            new, bs, bk = self._step(P, P2, tok, prev_tok)
            P2, P = P, new
            cols.append((bs, bk))
            prev_tok = tok
        if not cols:
            return list(self.frozen_ops)
        ops, _ = self._backtrace(cols, self.col_offset, int(np.argmin(P)))
        return self.frozen_ops + ops

    @property
    def committed_count(self) -> int:
        return len(self.hyp)
