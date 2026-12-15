"""Synthetic evaluation of the alignment + tracker layer.

    python backend/tools/eval_alignment.py --trials 300 --seed 1

What this measures: given a *transcript* that contains known recitation events (substitutions,
omissions, insertions, repetitions, restarts, self-corrections) plus optional simulated ASR
noise, how well does the tracker classify each reference word?

Known biases of this simulation (read before quoting numbers):
  * ASR noise is modelled as single-letter misspellings with confidence <= 0.8.  The tracker's
    near-miss rule targets exactly that, so "asr_noise_false_alert_rate" is optimistic.
  * Real recognizers also drop words, merge words and hallucinate; none of that is modelled.

What it does NOT measure: speech recognition.  No audio is involved.  The ASR-noise model
(random near-miss misspellings with low confidence) is a crude stand-in; real ASR errors on
classical Arabic must be measured with real recordings (see docs/BETA_TESTING.md).
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from mateen_core.matn import load_matn  # noqa: E402
from mateen_core.normalize import normalize_word, strip_diacritics  # noqa: E402
from mateen_core.tracker import (  # noqa: E402
    CORRECT,
    INCORRECT,
    SELF_CORRECTED,
    SKIPPED,
    UNCERTAIN,
    HypWord,
    RecitationTracker,
    TrackerConfig,
)

LETTERS = "ابتثجحخدذرزسشصضطظعغفقكلمنهوي"


def mutate(word: str, rng: random.Random) -> str:
    """One-letter change (substitute / delete / insert)."""
    w = list(word)
    if len(w) <= 2:
        return word + rng.choice(LETTERS)
    op = rng.random()
    i = rng.randrange(len(w))
    if op < 0.5:
        w[i] = rng.choice([c for c in LETTERS if c != w[i]])
    elif op < 0.75:
        del w[i]
    else:
        w.insert(i, rng.choice(LETTERS))
    return "".join(w)


def make_trial(passage, vocab, rng, n_events, asr_noise):
    ref = [strip_diacritics(w.display).strip("،:.؛()") for w in passage]
    truth = ["ok"] * len(ref)
    hyp: list[HypWord] = []
    events = {}
    candidates = list(range(3, len(ref) - 3))
    rng.shuffle(candidates)
    used = set()
    for i in candidates:
        if len(events) >= n_events:
            break
        if any(abs(i - u) < 4 for u in used):
            continue
        used.add(i)
        events[i] = rng.choice(["sub", "sub_near", "omit", "ins", "rep", "restart", "selfcorr"])
    i = 0
    while i < len(ref):
        ev = events.get(i)
        word = ref[i]
        if ev == "sub":
            other = rng.choice([v for v in vocab if normalize_word(v) != normalize_word(word)])
            hyp.append(HypWord(other, normalize_word(other), prob=rng.uniform(0.6, 1.0)))
            truth[i] = "err"
        elif ev == "sub_near":
            m = mutate(word, rng)
            hyp.append(HypWord(m, normalize_word(m), prob=rng.uniform(0.5, 1.0)))
            truth[i] = "err" if normalize_word(m) != normalize_word(word) else "ok"
        elif ev == "omit":
            truth[i] = "err"
        elif ev == "ins":
            hyp.append(HypWord(word, normalize_word(word)))
            x = rng.choice(vocab)
            hyp.append(HypWord(x, normalize_word(x), prob=rng.uniform(0.6, 1.0)))
        elif ev == "rep":
            k = rng.randint(1, 2)
            for j in range(max(0, i - k + 1), i + 1):
                hyp.append(HypWord(ref[j], normalize_word(ref[j])))
            hyp.append(HypWord(word, normalize_word(word)))
        elif ev == "restart":
            back = rng.randint(3, 8)
            for j in range(max(0, i - back), i + 1):
                hyp.append(HypWord(ref[j], normalize_word(ref[j])))
                if truth[j] == "err" and j < i:
                    truth[j] = "selfcorr"   # the reciter went back over an earlier error
        elif ev == "selfcorr":
            if rng.random() < 0.5:
                other, sub = mutate(word, rng), "selfcorr_near"     # slip on a similar form
            else:
                other, sub = rng.choice([v for v in vocab if normalize_word(v) != normalize_word(word)]), "selfcorr_far"
            if normalize_word(other) == normalize_word(word):
                other, sub = word + "ه", "selfcorr_near"
            hyp.append(HypWord(other, normalize_word(other), prob=rng.uniform(0.6, 1.0)))
            hyp.append(HypWord(word, normalize_word(word)))
            truth[i] = sub
        else:
            if asr_noise and rng.random() < asr_noise:
                m = mutate(word, rng)   # the reciter was right; the recognizer misspelled
                hyp.append(HypWord(m, normalize_word(m), prob=rng.uniform(0.1, 0.8)))
                truth[i] = "ok_asr_noise"
            else:
                hyp.append(HypWord(word, normalize_word(word), prob=rng.uniform(0.85, 1.0)))
        i += 1
    return hyp, truth


def evaluate(trials: int, seed: int, asr_noise: float, strict: bool) -> dict:
    rng = random.Random(seed)
    m = load_matn(ROOT / "data" / "matn" / "safinat_naja.json")
    vocab = sorted({strip_diacritics(w.display).strip("،:.؛()") for w in m.words if len(w.norm) >= 3})
    tot = dict(words=0, err=0, tp=0, fp=0, fn_accept=0, err_uncertain=0, ok_uncertain=0,
               noise_words=0, noise_false_alert=0, noise_uncertain=0, skipped_wrongly=0)
    cfg = TrackerConfig(strict=strict)
    for _ in range(trials):
        n = rng.randint(30, 70)
        start = rng.randrange(0, len(m.words) - n)
        passage = m.words[start:start + n]
        hyp, truth = make_trial(passage, vocab, rng, n_events=rng.randint(1, 4), asr_noise=asr_noise)
        t = RecitationTracker(passage, cfg)
        # feed in small committed chunks like the streaming layer does
        for k in range(0, len(hyp), 3):
            t.add_committed(hyp[k:k + 3])
            t.snapshot()
        t.finalize()
        snap = t.snapshot()
        for w, gt in zip(snap["words"], truth, strict=True):
            s = w["s"]
            tot["words"] += 1
            if s == SKIPPED:
                tot["skipped_wrongly"] += 1
            if gt == "err":
                tot["err"] += 1
                if s == INCORRECT:
                    tot["tp"] += 1
                elif s == UNCERTAIN:
                    tot["err_uncertain"] += 1
                elif s in (CORRECT, SELF_CORRECTED):
                    tot["fn_accept"] += 1
            else:
                if s == INCORRECT:
                    tot["fp"] += 1
                    if gt == "ok_asr_noise":
                        tot["noise_false_alert"] += 1
                if s == UNCERTAIN:
                    tot["ok_uncertain"] += 1
                if gt == "ok_asr_noise":
                    tot["noise_words"] += 1
                    if s == UNCERTAIN:
                        tot["noise_uncertain"] += 1
                if gt.startswith("selfcorr"):
                    key = gt if gt != "selfcorr" else "selfcorr_restart"
                    tot[key] = tot.get(key, 0) + 1
                    if s == SELF_CORRECTED:
                        tot[key + "_found"] = tot.get(key + "_found", 0) + 1
    pred = tot["tp"] + tot["fp"]
    return {
        "config": {"trials": trials, "seed": seed, "asr_noise": asr_noise, "strict": strict},
        "counts": tot,
        "precision": round(tot["tp"] / pred, 4) if pred else None,
        "recall": round(tot["tp"] / tot["err"], 4) if tot["err"] else None,
        "errors_flagged_uncertain": round(tot["err_uncertain"] / tot["err"], 4) if tot["err"] else None,
        "false_acceptance_rate": round(tot["fn_accept"] / tot["err"], 4) if tot["err"] else None,
        "false_alerts_per_100_words": round(100 * tot["fp"] / tot["words"], 3),
        "asr_noise_false_alert_rate": (round(tot["noise_false_alert"] / tot["noise_words"], 4)
                                       if tot["noise_words"] else None),
        "self_correction_recall": {
            k: round(tot.get(k + "_found", 0) / tot[k], 4)
            for k in ("selfcorr_near", "selfcorr_far", "selfcorr_restart") if tot.get(k)
        },
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=300)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--asr-noise", type=float, nargs="*", default=[0.0, 0.05])
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args()
    results = [evaluate(args.trials, args.seed, n, args.strict) for n in args.asr_noise]
    print(json.dumps(results, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
