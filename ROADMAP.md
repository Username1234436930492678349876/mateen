# Prioritised roadmap

## P0 — make the beta trustworthy (next Claude Code session)
1. Run `scripts\setup.ps1`, `download-model.ps1`, `run-tests.ps1` on Windows; fix anything platform-specific.
2. Confirm the GPU path (int8_float16 on the RTX 2050) and record `replay_wav.py` numbers.
3. `flutter pub get` / `flutter analyze` / `flutter test`; fix API drift; build a debug APK; test on the phone.
4. Import the user's edition of الرسالة الجامعة; run the BETA_TESTING.md protocol; collect 20+ recordings.
5. Tune `TrackerConfig` (confirm_words, near-miss thresholds, conf_low/high) **from those recordings**,
   not from the synthetic evaluation. Add the recordings' transcripts as regression tests.

## P1 — accuracy
6. Evaluate NVIDIA FastConformer (MSA+CA) under WSL2 against faster-whisper on the same recordings
   (WER, false alerts, false acceptance, latency). Finish `nemo_engine.py` (word timestamps, confidence).
7. Use word timing in the tracker: a pause before a correct word after an inserted word → self-correction.
8. Optional reference-free second pass: re-transcribe a disputed word span alone before alerting.
9. Obtain a complete, verified, legally reusable text of الرسالة الجامعة (public-domain lithograph
   or permissively licensed transcription), with variant apparatus against a printed edition.

## P2 — product
10. Process Nawawi 40, Waraqat, Alfiyya from OpenITI (separating editor material); look for
    Ajurrumiyya, Tuhfat al-Atfal, Jazariyya, Abu Shuja, al-Risala al-Mu'awana sources.
11. Library index + search; per-text progress map (which units are memorized).
12. Export/import of user history; per-user profiles for teachers.
13. iOS project; tablet layout.

## P3 — on-device
14. Port `mateen_core` alignment to Dart (≈600 lines; deterministic tests shared via JSON fixtures).
15. On-device ASR: whisper.cpp or sherpa-onnx (native streaming) once an Arabic model of acceptable
    accuracy exists; this removes the need for a computer on the same Wi-Fi.
16. Licence review before any commercial distribution (OpenITI CC BY-NC-SA; model licences).
