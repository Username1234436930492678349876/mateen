# Known limitations

## Content
* **الرسالة الجامعة: only the first 31 words are bundled** (verified). Import your edition to recite
  more. See data/sources/SOURCES.md.
* Secondary library: Bayquniyya (34 verses) and Safinat al-Naja (80 paragraphs) only; both are
  OpenITI digital texts, **not checked against print by a human**. OpenITI licence is non-commercial.
* No commentary/sharh separation tooling yet; imports are trusted as the user's text.

## Recognition
* Never run in the build environment. Accuracy on classical vocabulary, unusual names and fast
  recitation is unknown until measured with your voice.
* Pseudo-streaming, not native streaming: words are committed after two agreeing passes or a pause.
* No vowel (iʿrāb), pronunciation or tajwīd assessment. Tashkeel is ignored by design.
* Whisper can still "normalise" what it hears towards fluent Arabic; the system cannot detect a
  mistake the recognizer silently corrected. Test B4/D in BETA_TESTING.md targets this.
* faster-whisper word probabilities are only a rough confidence signal.

## Alignment
* A slip to an unrelated word followed by the right word is shown as an extra word + correct,
  not as a self-correction.
* ~18–20% of near-miss memorization errors are shown as *uncertain* rather than errors (by design).
* Errors are reported after 2 further words or a pause, not instantly.
* Highly repetitive passages can make jumps ambiguous.

## Apps
* **Flutter app: analysed and unit/widget-tested (Flutter 3.50), but no APK has been built or run on a
  phone yet.** 19 deprecation infos (`material.dart` → `material_ui`) remain. No APK is provided.
* The Android app needs the backend on a computer on the same Wi-Fi; no on-device recognition yet.
* Browser microphone works on `localhost` only (secure-context rule); phones should use the app.
* Plain HTTP/WS on the LAN (protected by a token, not encrypted). Use only on a trusted network.
* One active model per backend; at most 2 simultaneous sessions.
* iOS: not set up (path: `flutter create --platforms=ios`, add microphone usage description,
  local-network permission).

## Data
* History, mistakes and the revision schedule live in the backend's SQLite file on the computer;
  the phone keeps only settings.
* Spaced repetition is a simple SM-2 variant; difficult units are scheduled for immediate review.

## Performance
* `large-v3-turbo` needs an NVIDIA GPU; on CPU it takes ≈21 s per update (measured) and is unusable.
  CPU-only machines should use `small` (≈2 s per update). See docs/TEST_RESULTS.md.
