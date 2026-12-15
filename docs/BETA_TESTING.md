# Manual beta-testing protocol (your own recitation)

Goal: find out, with real audio, whether failures come from **speech recognition**,
**normalization** or **alignment** — and get numbers that were measured, not estimated.

## 0. Preparation (once)
1. `scripts\setup.ps1` then `scripts\download-model.ps1`.
2. `scripts\start-backend.ps1` and wait for "engine ready" in the browser at http://127.0.0.1:8765/.
3. Import the part of **الرسالة الجامعة** you have memorized from your own printed edition
   (استيراد نص → paste → معاينة → check every word against the book → حفظ). The bundled file only
   contains the verified 31-word opening.
4. Settings: turn on **وضع التشخيص** (debug) and **حفظ تسجيل الجلسة** (keep recordings) for the beta.
5. Use a quiet room, a headset or the laptop microphone at ~30–50 cm.

## A. Baseline (correct recitation)
| # | Do | Expect | Record |
|---|---|---|---|
| A1 | Recite a 20–40 word passage perfectly at your normal pace | Words appear within ~1–2 s; no red words | Note any red/amber words and the "heard" text |
| A2 | Same passage, fast | As A1 | Same |
| A3 | Same passage with long pauses (3–5 s) between phrases | Nothing turns red during pauses | Same |
| A4 | Same passage, pausal endings (waqf) vs connected reading | No difference (vowels are ignored) | Same |

## B. Deliberate mistakes (write down exactly what you did)
| # | Do | Expect |
|---|---|---|
| B1 | Replace one word with a clearly different word | That word red after ~2 more words (or after a pause); rest unaffected |
| B2 | Skip one word | Placeholder of that word turns red (omission) |
| B3 | Add a word | No red words; an insertion event in debug |
| B4 | Change one letter / suffix (e.g. عليه → عليهم) | Red **or** amber (uncertain). Note which. **Must not** be silently green — if it is, that is a false acceptance: report it with the debug text |
| B5 | Say a wrong word, then immediately the right one | "self-corrected" (gold underline) or green + insertion event |
| B6 | Make a mistake, go back 3–4 words, recite correctly | Self-corrected; continues without restart (workflow steps 7–10) |
| B7 | Repeat a phrase twice | No errors; repetition/restart event |
| B8 | Skip a whole sentence and continue | Skipped words greyed (not scored); continues |

## C. Robustness
| # | Do | Expect |
|---|---|---|
| C1 | Background noise (fan, distant TV) | Fewer words recognised maybe, but no burst of false errors |
| C2 | Cough / "umm" mid-passage | Ignored |
| C3 | Pause button, wait, resume | Continues; nothing lost |
| C4 | Stop Wi-Fi briefly (Android) | Reconnect message; session restarts cleanly |

## D. Diagnose each failure
Open the debug panel for the failing moment:

* **ASR text wrong** (the "committed" text does not match what you said) → recognition problem.
  Try `-Model large-v3`, a better mic position, or (later) the FastConformer engine.
* **ASR text right but word marked wrong** → normalization or alignment. Check the alignment table:
  which reference word was the heard word mapped to? If the mapping is right but the comparison
  failed, it is normalization (send the pair of words). If the mapping is wrong, it is alignment.
* **Word marked right but you said it wrong** → check the ASR text: if it shows the *correct*
  word although you said a wrong one, the recognizer "auto-corrected" you (hallucination risk) —
  the most important kind of bug to report.

## E. Numbers (measured offline from the kept recordings)
For each recording in `userdata\audio\`:

```powershell
.\.venv\Scripts\python backend\tools\replay_wav.py --wav userdata\audio\<id>.wav --text <your_import_id> `
    --start <first word id> --end <last word id> --said "<what you actually said>" --wrong <ids you got wrong>
```

It writes `reports\replay-*.json` with ASR WER (vs what you said), error-detection precision/recall,
false alerts, falsely accepted errors, inference time, commit latency and GPU memory. To find a
word ID, hover over the word in the web client's reading view (or see `/api/matn/<id>`).

Collect at least: 10 correct takes, 10 takes with one deliberate error each (B1/B2/B4 mixed).
That is enough for a first honest precision/recall estimate on *your* voice.
