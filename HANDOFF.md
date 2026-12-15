# Handoff: Claude Chat → Claude Code

Built 2026-12-15 in a Claude Chat cloud workspace (Linux, 2 CPUs, no GPU, no microphone; Hugging Face,
pub.dev and most websites blocked; GitHub, PyPI and web search available).

## Completed
* Arabic normalization module with documented ignore/fold/tolerate/error policy.
* Incremental Viterbi alignment engine with forward/backward jumps, insertions, split/joined words,
  fixed-lag window; tracker with 8 word states, confirmation delay, uncertainty, self-correction,
  hints, results with qualified accuracy.
* Pseudo-streaming recognizer (Silero VAD v6, LocalAgreement-2, live-edge guard, dedup, trimming).
* faster-whisper engine (default, anti-hallucination settings); NeMo FastConformer adapter (untested).
* FastAPI backend: REST, WebSocket sessions, SQLite history/mistakes/SM-2 revision, import, token auth.
* Web test client (Arabic/English, RTL, light/dark, real microphone via AudioWorklet, debug panel,
  history/revision, import, settings).
* Flutter source: 13 screens + revision, services for REST/WebSocket/microphone.
* Data: verified opening of الرسالة الجامعة (31 words), Bayquniyya (34 verses, 2 recorded variants),
  Safinat al-Naja (80 paragraphs) with provenance and rights.
* Tools: synthetic alignment evaluation, WAV replay/measurement, data builder.
* Scripts, docs, this handoff.

## Actually tested (see docs/TEST_RESULTS.md)
* 66 backend tests pass (normalization, alignment scenarios, streaming with a fake engine, server
  + WebSocket with simulated text, importer, data integrity).
* Synthetic evaluation: 400 trials (precision 1.00 / recall 0.82 / 0 false acceptances without
  ASR noise; strict mode shown to be unsafe with noise).
* Silero VAD model loads and runs (bundled in faster-whisper).
* Backend started for real (`--engine none`); web client exercised in headless Chrome with simulated input.

## NOT tested
* Any real speech recognition or real audio (no model, no microphone).
* GPU/CUDA on Windows, latency, memory.
* Browser microphone capture (AudioWorklet) — code path not executed.
* Flutter: not compiled, analysed or run; dependency versions not resolved (pub.dev blocked).
* PowerShell scripts: never executed.
* NeMo engine.

## Exact commands for the next session
```powershell
cd <extracted>\mateen
Get-ChildItem -Recurse scripts | Unblock-File
Set-ExecutionPolicy -Scope Process Bypass
scripts\setup.ps1                 # expect: "66 passed"
scripts\download-model.ps1
scripts\start-backend.ps1         # expect log: "loading faster-whisper model=large-v3-turbo device=cuda compute=int8_float16"
# open http://127.0.0.1:8765/, Settings → debug + keep recordings, recite a passage
.\.venv\Scripts\python backend\tools\replay_wav.py --wav userdata\audio\<id>.wav --text risala_jamia
cd flutter_app; flutter pub get; flutter analyze; flutter test; cd ..
scripts\build-android.ps1
```

## Important decisions (and why)
* Alignment on the backend (one tested implementation for both clients).
* faster-whisper large-v3-turbo as default (Windows-friendly, word probabilities, fits 4 GB);
  FastConformer CA model is the first accuracy experiment (docs/ASR_EVALUATION.md).
* Errors confirmed after 2 words or a pause (avoids alerts while the recognizer revises).
* Near misses → uncertain unless ASR confidence ≥ 0.85 (strict mode off by default; the evaluation
  shows strict mode produces many false alerts once recognizer noise is present).
* Only verified text is bundled; the user imports his edition rather than receiving reconstructed text.

## Recommended next tasks (in order)
1. Make setup/start work on Windows; confirm CUDA; record first `replay_wav.py` report.
2. Fix Flutter compile issues, build the APK, test on the phone over Wi-Fi.
3. Run docs/BETA_TESTING.md with the owner's recitation; turn transcripts of real takes into regression tests.
4. Calibrate tracker thresholds on real data; compare with FastConformer.
5. Source a complete legally reusable text of الرسالة الجامعة.

## Likely first problems
* `record` / `file_picker` API drift → `flutter pub upgrade --major-versions` and adapt.
* `CardThemeData` requires Flutter ≥ 3.27; on older Flutter use `CardTheme`.
* CUDA DLL lookup on Windows → `mateen_asr/cuda_windows.py`, docs/TROUBLESHOOTING.md.
* Windows Firewall blocking LAN mode.

Alignment latency snippet used for TEST_RESULTS.md:
```python
import time,sys; sys.path.insert(0,'backend')
from mateen_core.matn import load_matn
from mateen_core.tracker import RecitationTracker, hyp_words_from_text
from mateen_core.normalize import strip_diacritics
m=load_matn('data/matn/safinat_naja.json'); P=m.words[:2000]
t=RecitationTracker(P); ws=hyp_words_from_text(' '.join(strip_diacritics(w.display) for w in P))
lat=[]
for k in range(0,600,3):
    s=time.perf_counter(); t.add_committed(ws[k:k+3]); t.snapshot(); lat.append((time.perf_counter()-s)*1000)
lat.sort(); print(lat[len(lat)//2], lat[int(len(lat)*.95)])
```
