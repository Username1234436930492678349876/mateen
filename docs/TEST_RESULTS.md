# Test results

Environment of these runs: Claude Chat cloud workspace, Linux x86-64, 2 CPU cores, **no GPU,
no microphone, no internet access to Hugging Face**, Python 3.13.18, 2026-12-15.
Everything in "Measured" was actually executed. Nothing in this file is an estimate unless it says so.

## Measured

### Automated tests — 66 passed, 0 failed (`pytest`, 1.4 s)
| File | Tests | Covers |
|---|---|---|
| test_normalize.py | 12 | tashkeel/tatweel/dagger alef, alef/hamza/yaa/taa folding, Persian look-alikes, ligatures, punctuation, separators, genuine differences stay different, display text untouched, proclitics/fillers, numbers |
| test_alignment.py | 32 | perfect recitation; single/multiple substitutions; one/multiple omissions; added words; repeated word; repeated phrase/restart; restart after hesitation; immediate and go-back self-correction; no cascade after one error; skip passage + resume; resume from later start; unreached words hidden; similar neighbouring verses (Bayquniyya); ASR split/joined words; digits; low-confidence → uncertain; near miss → uncertain (strict → incorrect); pending until confirmed; pause confirms; partial updates never produce errors; provisional partial words; incremental = batch; long pauses; hints not counted; reveal; unrelated speech; fixed-lag window; regression for «أم»; ambiguous filler dropped only when not in passage |
| test_streaming.py | 8 | (fake engine — not real ASR) no duplicates/no drops over 32 s continuous speech with buffer trimming; endpoints; unstable word tails never committed; words crossing trim boundaries kept; silence → no inference; end-to-end streaming+tracker with one error and **no false alert at any intermediate step**; engine API is audio-only; Silero VAD v6 loads and rejects silence |
| test_server.py | 7 | auth required; token bootstrap; library/matn API; import preview/confirm/delete; WebSocket session (simulated text) with hint, results, history, deletion; bad-token rejection; SRS scheduling |
| test_importer_and_data.py | 7 | wording preserved exactly; poetry/lines import; bad input rejected; JSON round trip; bundled data integrity (sources, verification, rights, unique IDs, variant IDs); الرسالة الجامعة guarded to the verified 31 words; Bayquniyya structure |

### Synthetic alignment evaluation (`tools/eval_alignment.py --trials 400 --seed 7`)
**Text-level simulation — no audio, no speech recognizer.** Random 30–70-word passages from the
Safina with 1–4 injected events each (substitution, near-miss substitution, omission, insertion,
repetition, restart, self-correction). Full JSON: `reports/eval_alignment*.json`.

| Setting | Words | Real errors | Precision | Recall (→ incorrect) | Errors → uncertain | Falsely accepted | False alerts /100 words |
|---|---|---|---|---|---|---|---|
| default, no ASR noise | 20,217 | 402 | 1.000 | 0.821 | 0.179 | 0.000 | 0.00 |
| default, 5% simulated ASR misspellings | 20,311 | 412 | 0.988 | 0.803 | 0.197 | 0.000 | 0.02 |
| strict mode, 5% simulated ASR misspellings | 20,311 | 412 | 0.434 | 1.000 | 0.000 | 0.000 | 2.64 |

Self-correction recognised: 100% when the slip resembles the target word; 2–4% when the slip is an
unrelated word (logged as insertion + correct word instead); 67–71% for go-back corrections.

Caveats: the ASR-noise model (single-letter misspellings with confidence ≤ 0.8) matches the
tolerance rule by construction, so the noisy-row precision is optimistic; real recognizers also
drop, merge and invent words. Strict mode is therefore not recommended until real-audio numbers exist.

### Alignment speed
2,000-word passage, 3 committed words per update: median **4.3 ms**, p95 5.8 ms per update
(cloud CPU). Measured with the snippet in HANDOFF.md.

### Web client (headless Chrome screenshots, simulated input)
Library, text view with range selection, live tablet (hidden placeholders, ink-in correct words,
confirmed error, next-word marker), mistake popover, results page, dark theme, 390 px mobile width.
A horizontal-overflow bug on mobile was found and fixed (fieldset min-width).

### Bugs found by testing and fixed
1. «أم» was dropped as a hesitation filler (normalization hid a real word) → soft-filler rule + regression test.
2. LocalAgreement committed a truncated word fragment when two passes agreed on it → live-edge guard.
3. SRS scheduled failed items half a day later instead of immediately.
4. Recitation tablet repainted the first word as hidden after restoring state (web client).
5. Mobile horizontal overflow in the debug panel (web client).

## NOT tested here (must be done on the target machine)
* Real speech recognition (faster-whisper model was never loaded: model download blocked).
* Any real audio: accuracy on classical Arabic, WER, latency, GPU memory, CPU usage.
* Microphone capture in the browser (AudioWorklet) and on Android.
* The Flutter app: **not compiled, not analysed, not run** (no Flutter/Dart SDK reachable). Only a
  bracket/string balance check and an import/class-existence check were run on the 23 Dart files.
* PowerShell scripts (no PowerShell available) — written for Windows PowerShell 5.1 and 7, unexecuted.
* NeMo FastConformer engine adapter.

## Targets (not measurements)
Responsive UI during inference; correct-word reveal ≈ 1 s where feasible; low false-alert rate;
reliable resynchronisation after errors. Accuracy takes precedence over latency.

## Target machine — first run (Windows 11, Core Ultra 7 155H, RTX 2050 4 GB, 2026-12-15)
Measured on the owner's laptop via Claude Code. Python **3.14.4** (the only one installed).
* All requirements (incl. ctranslate2 4.9.3, onnxruntime 1.32.0, faster-whisper 1.2.1) and the
  CUDA 12 / cuDNN 9 wheels installed from binary wheels on Python 3.14 — no source builds.
* `pytest`: 67 passed (66 + new regression test for CUDA warm-up fallback).
* `download-model.ps1`: large-v3-turbo, 8 files, 1.51 GB. Note: the HF repo
  `mobiuslabsgmbh/faster-whisper-large-v3-turbo` now redirects to `dropbox-dash/...`; start with
  `-Offline` once downloaded so start-up makes no network request.
* Backend start (`-Offline`): model load on `cuda / int8_float16` ≈ 10 s; first (warm-up) decode of
  1 s synthetic noise ≈ 3.6 s incl. CUDA initialisation → "CUDA warm-up decode OK".
* Idle footprint after load: **945 MiB VRAM**, backend process ≈ 230 MB working set; system RAM
  free ≈ 4.5 GB of 15.5 GB (other apps were using most of it); CPU ≈ 1–5 %.
* Not yet measured: real recitation accuracy, latency and VRAM under continuous speech.

## Open-source preparation run (Windows 11, Core Ultra 7 155H, 16 GB, RTX 2050 4 GB, 2026-12-15)
Measured with Claude Code on the target laptop. Python 3.14.4, Flutter 3.50.1 / Dart 3.14.0.

### Automated checks
| Check | Result |
|---|---|
| Backend `pytest` (release tree) | **81 passed**, 0 failed, ≈4 s (67 original + 14 new regression tests) |
| `ruff check` (backend) | clean |
| `mypy` (`mateen_core`, `mateen_asr`, `mateen_server`) | clean (Windows and `--platform linux`) |
| Synthetic alignment evaluation (400 trials, seed 7, noise 0 and 0.05) | **byte-identical** to `reports/eval_alignment.json` from the Linux run |
| `flutter pub get` | resolved (first time ever) |
| `flutter analyze` | 0 errors, 0 warnings; 19 *info* notices: `package:flutter/material.dart` deprecated in favour of `material_ui` (Flutter ≥ 3.47) |
| `flutter test` | **4 passed** (3 model tests + new widget smoke test) |
| `scripts\build-android.ps1` | `flutter create`, manifest patch and tests ran; **APK not built**: Gradle could not open its loopback socket inside the agent sandbox ("Unable to establish loopback connection"). Needs a normal terminal. |

### Speech-recognition speed (synthetic English TTS audio — speed only, NOT Arabic accuracy)
No Arabic voice or recording was available, so a 13.4 s sentence spoken by the built-in Windows
English voice was decoded with Mateen's `FasterWhisperEngine` (same settings as live sessions).
Median of 3 decodes per length; each value is one full pass over the buffer (pseudo-streaming
re-decodes the growing buffer, so this is the per-update cost).

| Model / device | Load | 3 s audio | 6 s | 10 s | 13.4 s |
|---|---|---|---|---|---|
| large-v3-turbo, cuda int8_float16 | 6.4 s | 1.00 s | 1.13 s | 1.24 s | 1.29 s |
| large-v3-turbo, cpu int8 | 5.2 s | 20.7 s | 20.9 s | 21.0 s | 21.3 s |
| small, cuda int8_float16 | 5.3 s | 0.46 s | 0.63 s | 0.75 s | 0.88 s |
| small, cpu int8 | 3.2 s | 2.02 s | 2.07 s | 2.30 s | 2.38 s |

* GPU memory used by large-v3-turbo after load: **+945 MiB** (945 → 1890 MiB on the card).
* Conclusion: large-v3-turbo on CPU is unusable for live recitation; CPU-only machines need `small`
  (≈2 s per update — usable but slow). The engine now logs a warning in that case.
* Not measured: Arabic recognition accuracy, error-detection precision/recall on real recitation,
  latency under continuous speech, the browser microphone path, the Android app on a phone.

### Web client against the real GPU backend
Backend started with `--offline` (cuda/int8_float16, warm-up decode OK), web client opened in a
browser: library, text view, range selection, live session with **simulated (typed) input** — the
deliberate substitution «أنواع» for «أقسام» was confirmed as an error, results page and debug panel
rendered, and the "simulated input" warning was shown on the session and results.

### Bugs found and fixed in this run (each has a regression test in `tests/test_regressions.py`)
6. Aligner memo tables used `functools.lru_cache` on methods, keeping every session's aligner alive.
7. `/api/bootstrap` accepted any `Host` header, so a DNS-rebinding page could read the token.
8. The access token appeared in access-log lines (`/ws/recite?token=…`); now redacted.
9. Token comparison was not constant-time; empty tokens are now rejected explicitly.
10. `python -m mateen_server` without the script, and `replay_wav.py`, ignored `./models` and would
    download the 1.6 GB model again into the Hugging Face cache.
11. CUDA DLL folders were added to the search path twice.
12. The debug alignment table showed substitutions as plain "match".
13. `build-android.ps1`: `flutter create` added its template counter-app test, which failed and
    stopped the build (a real widget test now occupies that path).
