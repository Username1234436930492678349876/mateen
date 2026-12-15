<div align="center">

# Mateen · متين

**A local, privacy-first recitation companion for memorizing Islamic scholarly texts (المتون العلمية).**
Hide a passage, recite it from memory, and Mateen listens. It reveals the words you got right,
flags real memorization mistakes, and says *uncertain* when it cannot tell.

[![CI](https://github.com/Username1234436930492678349876/mateen/actions/workflows/ci.yml/badge.svg)](https://github.com/Username1234436930492678349876/mateen/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/code-Apache--2.0-0E4D3C.svg)](LICENSE)
[![Data: see data/README](https://img.shields.io/badge/texts-PD%20%2F%20CC%20BY--NC--SA-B08A3E.svg)](data/README.md)
![Status: alpha](https://img.shields.io/badge/status-alpha-A3362E.svg)

**English** · [العربية](README.ar.md)

<img src="docs/screenshots/web-recite-desktop.png" alt="Mateen recitation view: recited verses revealed, a confirmed mistake marked in red, upcoming words hidden" width="760">

<sub>Web client during a session (simulated input). Recited words appear, one confirmed mistake
is marked, and the next word is underlined. Words not yet reached stay hidden.</sub>

</div>

---

> **Project status: alpha (v0.1).** The alignment engine, Arabic normalization, backend and
> web client are implemented and covered by automated tests, and the speech model has been run
> on a consumer GPU. **Accuracy on real Arabic recitation has not been measured yet**, and the
> Android app has not been run on a phone. Also untested: browser microphone capture, the
> experimental NeMo engine, and running the CI workflow on GitHub. See [Test results](docs/TEST_RESULTS.md) and
> [Known limitations](docs/KNOWN_LIMITATIONS.md) before relying on it.

## Why Mateen?

Students memorizing a *matn* usually need a teacher or study partner to listen and correct
them. General speech-to-text tools are a poor substitute. They "fix" what you said towards fluent
Arabic, they cannot follow you when you skip or repeat a line, and they never admit doubt.

Mateen separates the two jobs:

1. **A speech recognizer that hears audio only.** It never receives the reference text, so it
   cannot "hallucinate" the correct answer for you.
2. **An independent, deterministic alignment engine** compares what was heard with the
   authentic text. It follows skips, repetitions, restarts and self-corrections, and only
   reports a mistake once it is confirmed.

The authentic text is never generated, completed or "corrected" by a model. Every bundled word
traces to a documented source ([data/sources/SOURCES.md](data/sources/SOURCES.md)).

## Features

Verified by automated tests and/or a manual run (see [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md)):

- **Live recitation tablet.** Words stay hidden until recited, then appear. Each word has one of
  eight states: hidden, correct, pending, incorrect, uncertain, skipped, hinted, self-corrected.
- **Robust alignment.** Handles substitutions, omissions, added words, repeated words and phrases,
  restarts, self-corrections, skipping ahead and resuming, and neighbouring verses that look alike.
  It also handles ASR quirks: split or joined words, digits, and hesitation sounds.
- **Honest scoring.** Mistakes are confirmed after two more words or a pause, so there are no
  flickering alerts. Near misses with low recognizer confidence are shown as *uncertain*, not
  wrong. Hinted words never count as memorized.
- **Arabic normalization** with a documented policy. Tashkeel, tatweel and punctuation are ignored.
  Alef, hamza, yaa and taa marbuta variants are folded. Real differences (a missing «و», a
  different word) remain errors. See [docs/NORMALIZATION.md](docs/NORMALIZATION.md).
- **History, mistakes and spaced repetition** (SM-2 variant) in a local SQLite file.
- **Import your own edition** as plain text or JSON. Its wording is stored exactly as pasted.
- **Arabic-first, bilingual UI** (Arabic and English, right-to-left, light and dark themes).
  Matn text uses the Amiri typeface.
- **Developer tools.** A debug panel shows the raw recognizer output and every alignment decision.
  A WAV replay tool and a synthetic evaluation harness are included.

Implemented but **not yet verified end to end**: browser microphone capture, the Android app on a
device, and the experimental NVIDIA NeMo FastConformer engine.

## How it works

```mermaid
flowchart LR
    subgraph Client["Client — web browser or Android app"]
        MIC["Microphone<br/>PCM16, 16 kHz"]
        UI["Recitation tablet<br/>word states"]
    end
    subgraph Backend["Mateen backend — your computer (Python, FastAPI)"]
        WS["WebSocket session<br/>token-protected"]
        VAD["Silero VAD"]
        ASR["Speech recognizer<br/>faster-whisper<br/><i>audio only</i>"]
        ALN["Alignment engine<br/>incremental Viterbi"]
        TRK["Recitation tracker<br/>confirm · uncertain · hints"]
        TXT[("Authentic texts<br/>data/matn/*.json")]
        DB[("SQLite<br/>history · SRS")]
    end
    MIC -- audio frames --> WS --> VAD --> ASR
    ASR -- recognized words --> ALN
    TXT -- reference words --> ALN
    ALN --> TRK -- updates --> WS -- JSON --> UI
    TRK --> DB
```

The recognizer and the reference text only meet inside the alignment engine, which is plain,
tested Python ([docs/ALIGNMENT.md](docs/ALIGNMENT.md)). Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Quick start (Windows)

Requirements: Windows 10/11, Python 3.10 or newer, and Chrome or Edge. An NVIDIA GPU with ≥ 4 GB
of VRAM is strongly recommended (see [hardware](#hardware-and-performance)).

```powershell
git clone https://github.com/Username1234436930492678349876/mateen.git
cd mateen
Set-ExecutionPolicy -Scope Process Bypass   # this window only, no admin needed

scripts\setup.ps1              # creates .venv, installs the backend (+ CUDA libraries if an NVIDIA GPU is found), runs the tests
scripts\download-model.ps1     # one time: speech model large-v3-turbo (~1.5 GB) into .\models
scripts\start-backend.ps1 -Offline
```

Open **http://127.0.0.1:8765/**. Choose a text in **المكتبة** (Library), click the first and last
word of the passage, press **ابدأ التسميع** (Start), allow the microphone and recite.

CPU-only computer:

```powershell
scripts\download-model.ps1 -Model small
scripts\start-backend.ps1 -Device cpu -Model small -Offline
```

Linux and macOS can run the backend from source (`pip install -r backend/requirements.txt`, then
`python -m mateen_server` inside `backend/`). The helper scripts are Windows-only for now.
Full instructions, the Android app and options: [docs/INSTALLATION.md](docs/INSTALLATION.md) ·
problems: [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

## Hardware and performance

Measured on an Intel Core Ultra 7 155H laptop with 16 GB RAM and an RTX 2050 (4 GB). This is
**decoding speed only**, measured with synthetic speech, not Arabic accuracy:

| Setup | Time per recognition update (3–13 s of audio) | GPU memory |
|---|---|---|
| large-v3-turbo, NVIDIA GPU (default) | ≈ 1.0–1.3 s | ≈ 0.95 GB |
| small, NVIDIA GPU | ≈ 0.5–0.9 s | less |
| small, CPU only | ≈ 2.0–2.4 s (usable, slow) | — |
| large-v3-turbo, CPU only | ≈ 21 s (**not usable**) | — |

The alignment engine itself takes ≈ 4 ms per update on a 2,000-word text. Disk space: about
2 GB for the Python environment and 1.5 GB for the default model.

## Texts

| Text | Bundled | Status |
|---|---|---|
| الرسالة الجامعة — al-Habib Ahmad b. Zayn al-Habashi | opening only (31 words) | wording verified against a quoted source; **import your edition for more** |
| المنظومة البيقونية — al-Bayquni | complete (34 verses) | OpenITI digital text, collated with a second witness; not yet checked against print |
| متن سفينة النجاة — Salim b. Sumayr al-Hadrami | complete (80 paragraphs) | OpenITI digital text; not yet checked against print |

Any other text can be imported (plain text or JSON) and is labelled *user-provided*. The pre-modern
works are in the public domain. The OpenITI transcriptions are licensed **CC BY-NC-SA 4.0**
(non-commercial). See [data/README.md](data/README.md) and [data/sources/SOURCES.md](data/sources/SOURCES.md).
Correcting and adding texts is one of the most valuable ways to contribute.

## Privacy

- Speech recognition runs **on your computer**. No audio or text is sent to any server or cloud API.
- The backend listens on `127.0.0.1` only. LAN access for the Android app is an explicit opt-in
  (`-Lan`), and every API and WebSocket call needs a random access token.
- **Recordings are not stored** unless you turn on "keep recordings" in Settings (off by default).
- No accounts, analytics or telemetry. The only network access is the one-time model download
  from Hugging Face (skip it with `-Offline` once the model is downloaded).

Details: [PRIVACY.md](PRIVACY.md) · [SECURITY.md](SECURITY.md).

## Limitations

- Accuracy on real classical-Arabic recitation is **not yet measured**. This is the next milestone.
- Mateen does not judge tashkeel, iʿrāb, pronunciation or tajwīd, by design.
- Whisper can silently "correct" a mistake towards the expected word. Mateen cannot flag a mistake
  the recognizer never heard.
- Updates are pseudo-streaming. A mistake is shown after two more words or a short pause.
- The Android app needs the backend running on a computer on the same Wi-Fi.

Full list: [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md).

## Roadmap

Next: real-recitation evaluation and tuning, a verified complete text of الرسالة الجامعة, an
Android release, more mutun, and on-device recognition. See [ROADMAP.md](ROADMAP.md).

## Contributing

Contributions are welcome from developers, **Arabic speakers, teachers and students of the
mutun**, testers and writers. You can verify a text, record a test recitation, improve the
Arabic UI, or work on the aligner. Start with [CONTRIBUTING.md](CONTRIBUTING.md) and the issues
labelled `good first issue`. Please follow the [Code of Conduct](CODE_OF_CONDUCT.md).

## Documentation

| | |
|---|---|
| [Installation](docs/INSTALLATION.md) · [Troubleshooting](docs/TROUBLESHOOTING.md) | Setup on Windows, CPU mode, Android, from source |
| [Architecture](docs/ARCHITECTURE.md) · [API](docs/API.md) | Components, threading, REST and WebSocket protocol |
| [Alignment](docs/ALIGNMENT.md) · [Normalization](docs/NORMALIZATION.md) | How recitation is compared with the text |
| [ASR evaluation](docs/ASR_EVALUATION.md) · [Beta testing](docs/BETA_TESTING.md) | Engine choice and the real-recitation test protocol |
| [Data format](docs/DATA_FORMAT.md) · [Sources](data/sources/SOURCES.md) | Matn JSON format and provenance of every text |
| [Test results](docs/TEST_RESULTS.md) · [Known limitations](docs/KNOWN_LIMITATIONS.md) | What has and has not been verified |

## License

| Part | Licence |
|---|---|
| Source code (`backend/`, `web/` code, `flutter_app/lib`, `scripts/`, docs) | [Apache License 2.0](LICENSE) |
| `data/matn/bayquniyya.json`, `data/matn/safinat_naja.json` | **CC BY-NC-SA 4.0** (OpenITI transcriptions; non-commercial, share-alike) |
| `data/matn/risala_jamia.json` (31-word opening) | Public domain |
| Amiri and Noto Sans Arabic fonts | SIL Open Font License 1.1 |

The Apache-2.0 licence does **not** apply to the text assets. Details:
[data/README.md](data/README.md) · [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
