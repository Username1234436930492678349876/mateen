# Backend API

Base URL: `http://127.0.0.1:8765` (or the LAN address printed by `start-backend.ps1 -Lan`).
Authentication: header `x-mateen-token: <token>` (REST) or `?token=<token>` (WebSocket). The token
is in `userdata/access_token.txt` and printed in LAN mode. `GET /api/bootstrap` returns it only
to clients on the same computer.

## REST
| Method & path | Description |
|---|---|
| `GET /api/health` | No auth. `{ok, version, engine}` |
| `GET /api/bootstrap` | Loopback only. `{token}` |
| `GET /api/info` | Engine status/model/device, normalization version, library load errors |
| `GET /api/library` | Summaries of all texts |
| `GET /api/matn/{id}` | Full text: meta + chapters → sections → units → words `{id, i, d (display), n (norm), h (hemistich), end}` |
| `POST /api/import/preview` | `{format: "text"|"json", content, title, author?, mode: "auto"|"lines"}` → `{matn, summary, preview}` |
| `POST /api/import/confirm` | `{matn}` (from preview) → saved in `userdata/imports/` |
| `DELETE /api/matn/{id}` | Imported texts only |
| `GET /api/sessions[?text_id=]`, `GET /api/sessions/{id}` | History incl. results |
| `DELETE /api/sessions/{id}`, `DELETE /api/sessions` | Delete one / all (also deletes recordings and SRS data) |
| `GET /api/mistakes[?text_id=]`, `GET /api/difficult/{text_id}` | Mistake log, most-missed words |
| `GET /api/revision` | Spaced-repetition items with `is_due`, `preview` |
| `GET /api/progress` | Per-text sessions, words recited, recent accuracy |

## WebSocket `/ws/recite?token=…`
Client → server

| Message | Meaning |
|---|---|
| `{"type":"start","text_id","start_word_id","end_word_id","sample_rate":16000,"settings":{strict,confirm_words,retain_audio,debug}}` | Start (or replace) the session |
| binary frames | PCM16 little-endian mono audio at `sample_rate` (16 kHz recommended; others are resampled) |
| `pause` / `resume` / `hint` / `reveal` / `restart` / `stop` | Controls (`stop` → results) |
| `{"type":"debug_text","text":"…"}` | **Simulated recognizer output** for development; flagged in every update and result |

Server → client

| Message | Content |
|---|---|
| `ready` | `session_id`, `words:[{i,id,d,u,h,end}]`, `engine` |
| `update` | `words` (changed entries `{i, s, p, heard?, err?, unc?, sim?, prob?, n?}`), `counts`, `progress`, `frontier`, `alerts` (newly confirmed errors), `events` (insertion/repetition/restart/skip), `asr {committed, partial}`, `vad {speaking, silence}`, `latency`, `hint?`, `debug?` |
| `status` | `paused` / `listening` / `restarted` |
| `results` | Summary (see tracker.results) + final full update |
| `error` | `{message, code?}` — e.g. `engine_not_ready` |

Word state `s`: `hidden, correct, pending, incorrect, skipped, uncertain, hinted, self_corrected`;
`p` = provisional (seen only in a partial hypothesis).
