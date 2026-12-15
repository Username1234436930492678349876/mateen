# Arabic normalization policy

Code: `backend/mateen_core/normalize.py` (`NORMALIZATION_VERSION = 1`). Tests: `tests/test_normalize.py`.

Two representations are kept for every word and never mixed:

* **display** — the authentic token exactly as stored (tashkeel, punctuation, spelling). The UI
  may hide tashkeel *visually* (a display option) but the stored text is never modified.
* **norm** — the comparison key used by the aligner, derived from display text and from ASR output
  by the same function.

## Ignored (removed; never reported)
| Difference | Why |
|---|---|
| Tashkeel: fatḥa, ḍamma, kasra, tanwīn, shadda, sukūn, madda mark, dagger alef, Qur'anic annotation marks | Current ASR models do not output reliable vowels; Mateen does **not** assess vowel endings or tajwīd. |
| Tatweel (ـ) | Typography. |
| Punctuation, verse separators (… * …) | Layout. |
| Arabic presentation-form ligatures | Unicode encoding. |
| Persian/Urdu look-alike letters (ک ی ہ ھ ے) | Whisper sometimes emits them for Arabic letters. |
| Arabic-Indic / Persian digits | Converted to ASCII digits. |

## Folded (treated as the same letter)
| Fold | Why |
|---|---|
| أ إ آ ٱ → ا | Hamzat al-qaṭʿ/waṣl and madda are written inconsistently by ASR and editions. |
| ى → ي | Spelling convention. |
| ة → ه | In pause (waqf) tā' marbūṭa is pronounced as h; ASR confuses them. |
| ؤ → و, ئ → ي | Hamza seat conventions. |

## Tolerated (decided by the tracker, not by normalization)
* **Near misses** — one letter edit, or similarity ≥ 0.75 — are reported as **uncertain** unless
  the ASR confidence is ≥ 0.85 (or *strict mode* is on). This is where ASR spelling errors live.
* **Low ASR confidence** (< 0.40) — any mismatch is **uncertain**.
* **ASR digit for a number word** ("6" for «ستة») — correct.
* **Split / joined words** («لا إله» vs «لاإله», «عبد الله» vs «عبدالله») — the aligner can merge
  two hypothesis words into one reference word or vice versa.
* **Detached proclitic** — a standalone و ف ب ل ك emitted by ASR is joined to the next word.
* **Hesitation sounds** — removed. Ambiguous ones that are also real words («ام» = «أم», «اه»)
  are removed only when that word does not occur in the passage (a bug where «أم» was
  silently dropped was found by the evaluation and fixed; regression test included).

## Errors (never normalized away)
A different word or root, an added/missing conjunction or particle («وأشهد» vs «أشهد»), a
different pronoun suffix («عليه» vs «عليهم»), a missing word. Tests assert these stay distinct.

## Not handled (known gaps)
* Pausal vs connected pronunciation beyond tā' marbūṭa (e.g. tanwīn-alif in waqf) — irrelevant
  because vowels are ignored, but tajwīd-level checking is out of scope.
* Dialectal pronunciations transcribed with different letters (ث/ت, ذ/د, ق/ء) — these become
  substitutions / uncertain near-misses. Measure with real recordings before adding folds:
  every fold can hide a genuine mistake.
