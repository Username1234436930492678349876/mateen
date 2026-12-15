# Alignment engine

Code: `backend/mateen_core/align.py` (decoder) and `backend/mateen_core/tracker.py` (word states).
Tests: `tests/test_alignment.py`, `tests/test_streaming.py`; evaluation: `tools/eval_alignment.py`.

## Model
The reciter walks through the reference passage. Each recognized word is explained as one of:

| Transition | Cost | Interpreted as |
|---|---|---|
| next reference word | match cost | correct / substitution |
| jump forward k words | min(k × 1.0, 3.5) + match | omission (k < 6) or deliberate skip (k ≥ 6) |
| jump back d words (incl. d = 0) | min(0.55 + 0.04·d, 1.6) + match | repetition / restart / self-correction |
| stay | 1.0 × (1 − 0.5·(1 − ASR prob)) | insertion (extra word; cheaper for low-confidence ASR words) |
| one hyp word = two ref words | 0.05 + similarity cost | ASR joined two words |
| two hyp words = one ref word | 0.05 + similarity cost | ASR split a word |

Match cost: 0 for identical normalized forms, 0.05 for digit/number-word, otherwise
`0.30 + 0.90 × (1 − normalized Levenshtein similarity)`.

Decoding is Viterbi over frontier states (last matched reference index). Each committed ASR
word adds one DP column in O(N) numpy operations — concave jump costs are evaluated with prefix /
suffix minima, no O(N²) loops. Partial words are decoded on a temporary copy, so revisions of the
recognizer's partial hypothesis cannot corrupt stored state. Backpointers are kept for a fixed-lag
window (400 words); older decisions are frozen. Measured: ≈4 ms per update on a 2,000-word passage
(cloud CPU; see TEST_RESULTS.md).

Because the best path is recomputed after every update, earlier interpretations can change
("that was a repetition, not a substitution"). That is the reason for the confirmation delay below.

## From path to word states
* Gaps in the path become omissions (incorrect) or, if ≥ 6 words, a deliberate skip (not scored).
* A backward jump is a repetition (< 3 words) or restart (≥ 3) — not an error.
* A word's state is decided by its **last** attempt; a wrong attempt followed by a correct one is
  **self-corrected**. An inserted word right before a correct word that resembles it (similarity
  ≥ 0.5) counts as a failed attempt at that word.
* **Pending**: a mismatch is not reported until `confirm_words` (default 2) more committed words
  follow it, or the reciter pauses (VAD endpoint), or the session ends. Partial-transcript words
  never produce errors; correct partial words are shown as *provisional*.
* An alert (vibration/sound) fires once per newly confirmed error.

## Known weaknesses (from the evaluation)
* A slip to an unrelated word followed by the right word is logged as an *insertion* + correct
  word, not as a self-correction (self-correction recall ≈ 2–4% for that case; 100% when the
  slip resembles the target). Text alone cannot distinguish the two; word timing could.
* Near-miss memorization errors with medium ASR confidence become *uncertain* (≈18–20% of
  injected errors in the simulation) — deliberate: uncertainty is preferred over false alerts.
* Very repetitive texts (the same phrase several times in one passage) can make jumps ambiguous;
  the locality bias in the jump costs usually resolves it, but it is the first thing to inspect in
  debug mode if alignment looks wrong.
