# Architecture

```
 Android app (Flutter) ─┐                     ┌─────────────── backend (Python, FastAPI) ───────────────┐
 Browser test client  ──┼─ WebSocket /ws/recite│  RecitationSession (one per connection)                 │
   PCM16 16 kHz frames  │  JSON commands ─────►│    inbox (audio + commands, thread-safe)                │
                        │  JSON updates  ◄─────│    └─ work() on the single inference thread:            │
                        │                      │         StreamingRecognizer  (mateen_asr)               │
 REST /api/*  ──────────┘                      │           ├─ StreamingVAD (Silero v6 ONNX)              │
   library, import, history, revision          │           └─ ASREngine.transcribe(audio)  ◄── audio only│
                                               │         RecitationTracker    (mateen_core)              │
                                               │           └─ IncrementalAligner (Viterbi with jumps)    │
                                               │  Storage (SQLite: sessions, mistakes, SRS)              │
                                               │  Library (data/matn/*.json + userdata/imports/*.json)   │
                                               └─────────────────────────────────────────────────────────┘
```

## Packages
| Package | Depends on | Purpose |
|---|---|---|
| `mateen_core` | numpy, rapidfuzz | Pure logic: normalization, matn model/loader, importer, aligner, tracker. No I/O, no ASR. Reusable from any client or a future on-device port. |
| `mateen_asr` | numpy, faster-whisper / NeMo (optional), onnxruntime | Engines, VAD, pseudo-streaming. Knows nothing about reference texts. |
| `mateen_server` | FastAPI, uvicorn | Sessions, REST + WebSocket, SQLite, security. |
| `web/` | — | Vanilla JS test client served by the backend (no build step, no CDN). |
| `flutter_app/` | record, web_socket_channel, http, shared_preferences, file_picker | Android-first app; renders states computed by the backend. |

## Key decisions
1. **Alignment runs on the backend**, shared by both clients, so there is one implementation to test.
   An on-device version would port `mateen_core` (≈600 lines, no dependencies beyond Levenshtein).
2. **ASR never sees the reference** (anti-hallucination). Enforced by the engine interface and a test.
3. **Single inference thread**: one GPU, one model; the event loop only queues audio, so the UI
   and WebSocket stay responsive during inference.
4. **Pseudo-streaming with LocalAgreement-2 + live-edge guard + VAD endpoints** (see ASR_EVALUATION.md).
5. **Errors are confirmed, not instant**: pending → incorrect after 2 more words or a pause.
6. **Security defaults**: 127.0.0.1 only; LAN mode is explicit (`-Lan`); every API/WS call needs a
   random access token; the token is handed out automatically only to clients on the same computer;
   no telemetry; audio is not stored unless the user enables it.
7. **Data format**: JSON matn files with display text only; words, stable IDs and normalized forms
   are derived deterministically (DATA_FORMAT.md).

## Session protocol
See `docs/API.md`.
