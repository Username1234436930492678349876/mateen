# CLAUDE.md — Mateen (متين)

## Purpose
Memorization companion for Islamic scholarly texts: the user recites a hidden passage, speech is
recognized locally, an independent alignment engine compares it with the authentic text, and the
UI reveals correct words, flags genuine mistakes and admits uncertainty. Primary test text:
الرسالة الجامعة (الحبيب أحمد بن زين الحبشي). The owner tests with his own recitation.

## Non-negotiable requirements
1. **Text authenticity.** Never generate, complete, paraphrase, "fix" or modernise matn text. Every
   word in `data/matn/` must trace to a source in `data/sources/SOURCES.md`. Imported text is stored
   exactly as given. Display text is never modified (only the separate `norm` key is).
2. **ASR independence.** The recognizer receives audio only — no reference text, prompt or hotwords
   (`test_engine_interface_receives_audio_only` must keep passing). Any contextual biasing needs an
   explicit false-acceptance evaluation first.
3. **Honest accuracy.** Prefer `uncertain` over a false alert or a false acceptance. Hinted words
   never count as memorized. Simulated (typed) input must be flagged everywhere and must not feed
   revision statistics.
4. **No fabricated results.** Report measured numbers separately from estimates. Update
   `docs/TEST_RESULTS.md` only with things that were actually run.
5. **Privacy/security.** Localhost by default, LAN only with `--lan`, token on every API/WS call,
   no telemetry, audio retention off by default.

## Architecture (details: docs/ARCHITECTURE.md)
* `backend/mateen_core` — pure logic (normalize, matn, importer, align, tracker). No I/O.
* `backend/mateen_asr` — engines (faster-whisper default; NeMo experimental), Silero VAD, LocalAgreement pseudo-streaming.
* `backend/mateen_server` — FastAPI app, WebSocket session (single inference thread), SQLite storage/SRS.
* `web/` — vanilla JS test client served at `/` (no build, no CDN).
* `flutter_app/` — Android-first client; renders states computed by the backend.

## Commands (Windows, repo root)
```powershell
scripts\setup.ps1                     # venv + deps + tests
scripts\download-model.ps1 [-Model small]
scripts\start-backend.ps1 [-Lan] [-Device cpu] [-Model small] [-NoEngine] [-Offline]
scripts\run-tests.ps1 [-SkipFlutter]  # pytest + synthetic eval (+ flutter analyze/test)
scripts\build-android.ps1 [-Release]  # flutter create (if needed), manifest patch, APK
.\.venv\Scripts\python backend\tools\replay_wav.py --wav <file> --text <id> [--said ...] [--wrong ...]
.\.venv\Scripts\python backend\tools\eval_alignment.py --trials 400 --seed 7
.\.venv\Scripts\python backend\tools\build_matn_data.py --openiti <dir with OpenITI repos>
```
Backend tests directly: `cd backend; ..\.venv\Scripts\python -m pytest`.

## Conventions
* Python ≥ 3.10, type hints, dataclasses, no new heavy dependencies in `mateen_core`.
* Any change to `normalize_word` output → bump `NORMALIZATION_VERSION`, update docs/NORMALIZATION.md, add tests.
* Any change to alignment costs or tracker thresholds → re-run `tools/eval_alignment.py` **and** the
  real-audio replays; record both in TEST_RESULTS.md.
* New engines implement `ASREngine` (`transcribe(audio) -> list[EngineWord]`) and nothing more.
* UI strings: web `web/i18n.js`, Flutter `lib/l10n.dart` — Arabic first, English second.
* Design tokens: emerald #0E4D3C, deep emerald #0A3329, ivory #FAF6EC, parchment #F2EBDA,
  gold #B08A3E, madder #A3362E (error), amber #B98318 (uncertain); Amiri for matn, Noto Sans Arabic for UI.

## Testing requirements
Every bug fix gets a regression test. Alignment changes must keep all scenarios in
`tests/test_alignment.py` green (perfect, substitutions, omissions, insertions, repetition, restart,
self-correction, skip/resume, similar verses, partial updates, pauses, normalization edge cases).

## Hardware limits (target)
Windows, Core Ultra 7 155H, 16 GB RAM, RTX 2050 **4 GB**. Default model large-v3-turbo int8_float16.
Do not assume more VRAM; large-v3 may not fit alongside other apps.

## Arabic notes
Tashkeel, tatweel, punctuation ignored; أإآٱ→ا, ى→ي, ة→ه, ؤ→و, ئ→ي folded. No vowel/tajwīd judging.
ASR may split/join words and emit digits — handled in the aligner. Soft fillers («ام», «اه») are
real words too: dropped only if absent from the passage.

## Current status / known bugs
See HANDOFF.md (what ran, what didn't) and docs/KNOWN_LIMITATIONS.md. Flutter code has never been
compiled; real ASR has never been run; PowerShell scripts never executed.
