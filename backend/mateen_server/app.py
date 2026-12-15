"""Mateen local backend: REST API + WebSocket recitation endpoint + static web client.

Run:  python -m mateen_server            (see scripts/start-backend.ps1)

Security defaults: binds to 127.0.0.1; every /api and /ws call needs the access token stored
in userdata/access_token.txt (the bundled web client on the same machine fetches it from
/api/bootstrap, which only answers loopback clients).  No telemetry, no external calls except
the one-time model download performed by the ASR library when a model is not cached yet.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import secrets
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from mateen_core.importer import parse_json, parse_text
from mateen_core.matn import Library, MatnError, load_matn_dict
from mateen_core.normalize import NORMALIZATION_VERSION

from .config import Settings
from .session import RecitationSession, SessionSettings
from .storage import Storage

log = logging.getLogger("mateen")
VERSION = "0.1.0"
MAX_SESSIONS = 2
_LOOPBACK = {"127.0.0.1", "::1", "localhost", "testclient"}
# Host names under which the bundled web client may fetch the token.  Checking the Host header
# (not only the peer address) defends /api/bootstrap against DNS-rebinding pages.
_LOCAL_HOSTNAMES = {"127.0.0.1", "localhost", "[::1]", "::1"}
_TOKEN_IN_URL = re.compile(r"(token=)[^&\s]+")


class _RedactTokenFilter(logging.Filter):
    """Removes ``token=...`` query values from uvicorn access-log lines."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(_TOKEN_IN_URL.sub(r"\1***", a) if isinstance(a, str) else a
                                for a in record.args)
        return True


def install_log_redaction() -> None:
    access = logging.getLogger("uvicorn.access")
    if not any(isinstance(f, _RedactTokenFilter) for f in access.filters):
        access.addFilter(_RedactTokenFilter())


def _host_name(host_header: str) -> str:
    """'127.0.0.1:8765' -> '127.0.0.1'; '[::1]:8765' -> '[::1]'."""
    h = host_header.strip().lower()
    if h.startswith("["):
        return h[: h.find("]") + 1] if "]" in h else h
    return h.rsplit(":", 1)[0] if h.count(":") == 1 else h


class EngineHolder:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.engine: Any = None
        self.status = "not_loaded"
        self.error: str | None = None
        self.load_started: float | None = None
        self.load_seconds: float | None = None

    def load_async(self) -> None:
        if self.settings.engine == "none":
            self.status = "disabled"
            return
        threading.Thread(target=self._load, daemon=True, name="engine-loader").start()

    def _load(self) -> None:
        self.status = "loading"
        self.load_started = time.time()
        try:
            s = self.settings
            if s.engine == "faster-whisper":
                from mateen_asr.engines.faster_whisper_engine import FasterWhisperConfig, FasterWhisperEngine
                self.engine = FasterWhisperEngine(FasterWhisperConfig(
                    model=s.model, device=s.device, compute_type=s.compute_type, beam_size=s.beam_size,
                    download_root=str(s.model_dir) if s.model_dir else None,
                    local_files_only=s.local_files_only))
            elif s.engine == "nemo":
                from mateen_asr.engines.nemo_engine import NemoFastConformerEngine
                self.engine = NemoFastConformerEngine(device=s.device)
            else:
                raise ValueError(f"unknown engine {s.engine!r}")
            self.status = "ready"
        except Exception as e:  # pragma: no cover - environment dependent
            log.exception("engine load failed")
            self.status = "error"
            self.error = f"{type(e).__name__}: {e}"
        finally:
            self.load_seconds = round(time.time() - (self.load_started or time.time()), 1)

    def info(self) -> dict[str, Any]:
        d: dict[str, Any] = {"status": self.status, "error": self.error, "configured": self.settings.engine,
                             "model": self.settings.model, "load_seconds": self.load_seconds}
        if self.engine is not None:
            d.update(self.engine.info.__dict__)
        return d


class ImportPreviewBody(BaseModel):
    format: str = Field(pattern="^(text|json)$")
    content: str = Field(max_length=2_000_000)
    title: str = Field(default="", max_length=200)
    author: str | None = Field(default=None, max_length=200)
    mode: str = Field(default="auto", pattern="^(auto|lines|verses|paragraphs)$")
    form: str | None = Field(default=None, pattern="^(prose|poetry)$")


class ImportConfirmBody(BaseModel):
    matn: dict[str, Any]


def create_app(settings: Settings | None = None, engine_override: Any = None) -> FastAPI:
    settings = settings or Settings.from_env()
    settings.ensure_token()
    install_log_redaction()
    settings.imports_dir.mkdir(parents=True, exist_ok=True)
    library = Library(settings.matn_dir, settings.imports_dir)
    storage = Storage(settings.data_dir / "mateen.db")
    engine = EngineHolder(settings)
    if engine_override is not None:
        engine.engine, engine.status = engine_override, "ready"
    infer_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="infer")
    active: dict[str, RecitationSession] = {}

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if engine_override is None:
            engine.load_async()
        yield
        infer_pool.shutdown(wait=False, cancel_futures=True)

    app = FastAPI(title="Mateen backend", version=VERSION, docs_url=None, redoc_url=None, lifespan=lifespan)
    app.state.settings, app.state.library, app.state.storage, app.state.engine = settings, library, storage, engine

    def token_ok(tok: str | None) -> bool:
        return bool(tok) and secrets.compare_digest(str(tok).encode(), settings.token.encode())

    def require_token(request: Request) -> None:
        tok = request.headers.get("x-mateen-token") or request.query_params.get("token")
        if not token_ok(tok):
            raise HTTPException(401, "missing or invalid access token")

    auth = [Depends(require_token)]

    # ------------------------------------------------------------- public
    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "app": "mateen", "version": VERSION, "engine": engine.status}

    @app.get("/api/bootstrap")
    def bootstrap(request: Request) -> dict[str, Any]:
        host = request.client.host if request.client else ""
        if host not in _LOOPBACK:
            raise HTTPException(403, "token is only handed out to clients on this computer")
        if _host_name(request.headers.get("host", "")) not in _LOCAL_HOSTNAMES:
            raise HTTPException(403, "open the web client via http://127.0.0.1 or http://localhost")
        return {"token": settings.token}

    # ------------------------------------------------------------ library
    @app.get("/api/info", dependencies=auth)
    def info() -> dict[str, Any]:
        return {"version": VERSION, "engine": engine.info(), "normalization_version": NORMALIZATION_VERSION,
                "library_errors": library.errors, "host": settings.host, "port": settings.port}

    @app.get("/api/library", dependencies=auth)
    def get_library() -> list[dict[str, Any]]:
        return library.list()

    @app.get("/api/matn/{matn_id}", dependencies=auth)
    def get_matn(matn_id: str) -> dict[str, Any]:
        try:
            return library.get(matn_id).to_api()
        except KeyError:
            raise HTTPException(404, "unknown matn") from None

    @app.post("/api/import/preview", dependencies=auth)
    def import_preview(body: ImportPreviewBody) -> dict[str, Any]:
        try:
            data = parse_json(body.content) if body.format == "json" else \
                parse_text(body.content, body.title, body.author, body.mode, body.form)
            m = load_matn_dict(data)
        except MatnError as e:
            raise HTTPException(400, str(e)) from e
        return {"matn": data, "summary": m.summary(), "preview": m.to_api()}

    @app.post("/api/import/confirm", dependencies=auth)
    def import_confirm(body: ImportConfirmBody) -> dict[str, Any]:
        data = body.matn
        data["user_imported"] = True
        if not str(data.get("id", "")).startswith("user_"):
            raise HTTPException(400, "imported ids must start with user_")
        try:
            m = load_matn_dict(data)
        except MatnError as e:
            raise HTTPException(400, str(e)) from e
        safe = "".join(ch for ch in m.id if ch.isalnum() or ch == "_")
        (settings.imports_dir / f"{safe}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1),
                                                           encoding="utf-8")
        library.reload()
        return {"id": m.id, "summary": m.summary()}

    @app.delete("/api/matn/{matn_id}", dependencies=auth)
    def delete_matn(matn_id: str) -> dict[str, Any]:
        if not matn_id.startswith("user_"):
            raise HTTPException(400, "only imported texts can be deleted")
        safe = "".join(ch for ch in matn_id if ch.isalnum() or ch == "_")
        p = settings.imports_dir / f"{safe}.json"
        if p.exists():
            p.unlink()
        library.reload()
        return {"deleted": matn_id}

    # ------------------------------------------------------ history/progress
    @app.get("/api/sessions", dependencies=auth)
    def sessions(text_id: str | None = None) -> list[dict[str, Any]]:
        return storage.list_sessions(text_id)

    @app.get("/api/sessions/{sid}", dependencies=auth)
    def session_detail(sid: str) -> dict[str, Any]:
        s = storage.get_session(sid)
        if not s:
            raise HTTPException(404, "unknown session")
        return s

    def _rm_audio(name: str | None) -> None:
        if name:
            p = settings.audio_dir / Path(name).name
            if p.exists():
                p.unlink()

    @app.delete("/api/sessions/{sid}", dependencies=auth)
    def delete_session(sid: str) -> dict[str, Any]:
        _rm_audio(storage.delete_session(sid))
        return {"deleted": sid}

    @app.delete("/api/sessions", dependencies=auth)
    def delete_all_sessions() -> dict[str, Any]:
        for f in storage.delete_all():
            _rm_audio(f)
        return {"deleted": "all"}

    @app.get("/api/mistakes", dependencies=auth)
    def mistakes(text_id: str | None = None) -> list[dict[str, Any]]:
        return storage.mistakes(text_id)

    @app.get("/api/difficult/{text_id}", dependencies=auth)
    def difficult(text_id: str) -> list[dict[str, Any]]:
        return storage.difficult_words(text_id)

    @app.get("/api/revision", dependencies=auth)
    def revision() -> list[dict[str, Any]]:
        out = []
        for r in storage.revision_due():
            try:
                m = library.get(r["text_id"])
                words = m.passage(r["start_word"], r["end_word"])
                r["preview"] = " ".join(w.display for w in words[:12])
                r["title_ar"] = m.meta.get("title_ar")
            except KeyError:
                r["preview"] = None
            out.append(r)
        return out

    @app.get("/api/progress", dependencies=auth)
    def progress() -> list[dict[str, Any]]:
        return storage.progress()

    # ---------------------------------------------------------- recitation
    def _unit_spans(m, passage, results) -> list[tuple[str, str, str]]:
        units = {}
        for mk in results.get("mistakes", []):
            if mk["state"] not in ("incorrect", "hinted"):
                continue
            w = passage[mk["i"]]
            if w.unit_id not in units:
                uw = [x for x in m.words if x.unit_id == w.unit_id]
                units[w.unit_id] = (uw[0].id, uw[-1].id, f"unit {w.unit_id}")
        return list(units.values())

    @app.websocket("/ws/recite")
    async def ws_recite(ws: WebSocket) -> None:
        if not token_ok(ws.query_params.get("token")):
            await ws.close(code=4401)
            return
        await ws.accept()
        loop = asyncio.get_running_loop()
        session: RecitationSession | None = None
        closed = asyncio.Event()

        async def send(msg: dict[str, Any]) -> None:
            try:
                await ws.send_text(json.dumps(msg, ensure_ascii=False))
            except Exception:
                closed.set()

        async def processor() -> None:
            nonlocal session
            while not closed.is_set():
                await asyncio.sleep(0.1)
                s = session
                if s is None:
                    continue
                try:
                    msgs = await loop.run_in_executor(infer_pool, s.work)
                except Exception as e:  # pragma: no cover
                    log.exception("session work failed")
                    await send({"type": "error", "message": f"recognition error: {e}"})
                    continue
                for m in msgs:
                    if m.get("type") == "results":
                        storage.save_session(s.id, s.matn.id, s.passage[0].id, s.passage[-1].id,
                                             s.started_wall, m["results"],
                                             _unit_spans(s.matn, s.passage, m["results"]))
                    await send(m)

        proc_task = asyncio.create_task(processor())
        try:
            while True:
                msg = await ws.receive()
                if msg.get("type") == "websocket.disconnect":
                    break
                if msg.get("bytes") is not None:
                    if session is not None:
                        if len(msg["bytes"]) > 512_000:
                            await send({"type": "error", "message": "audio frame too large"})
                            continue
                        session.queue_audio(msg["bytes"])
                    continue
                try:
                    cmd = json.loads(msg.get("text") or "{}")
                except json.JSONDecodeError:
                    await send({"type": "error", "message": "invalid JSON"})
                    continue
                kind = cmd.get("type")
                if kind == "start":
                    st = SessionSettings.from_dict(cmd.get("settings"))
                    if engine.engine is None and not (st.debug and cmd.get("allow_simulated")):
                        await send({"type": "error", "code": "engine_not_ready",
                                    "message": f"speech engine is {engine.status}" +
                                               (f": {engine.error}" if engine.error else "")})
                        continue
                    if len(active) >= MAX_SESSIONS and (session is None or session.id not in active):
                        await send({"type": "error", "message": "too many active sessions"})
                        continue
                    try:
                        m = library.get(cmd["text_id"])
                        passage = m.passage(cmd.get("start_word_id"), cmd.get("end_word_id"))
                    except (KeyError, TypeError) as e:
                        await send({"type": "error", "message": f"bad passage: {e}"})
                        continue
                    if session is not None:
                        active.pop(session.id, None)
                    sr = int(cmd.get("sample_rate") or 16000)
                    session = RecitationSession(m, passage, engine.engine or _NullEngine(), st,
                                                audio_dir=settings.audio_dir, input_rate=sr)
                    active[session.id] = session
                    await send({"type": "ready", "session_id": session.id, "text_id": m.id,
                                "words": [{"i": i, "id": w.id, "d": w.display, "u": w.unit_id,
                                           "h": w.hemistich, "end": w.unit_end} for i, w in enumerate(passage)],
                                "engine": engine.info(), "simulated_allowed": engine.engine is None})
                elif session is not None and kind in ("pause", "resume", "hint", "reveal", "restart", "stop"):
                    session.queue_command(kind)
                elif session is not None and kind == "debug_text":
                    session.queue_command("debug_text", str(cmd.get("text", ""))[:5000])
                elif kind == "ping":
                    await send({"type": "pong", "t": cmd.get("t")})
                else:
                    await send({"type": "error", "message": f"unexpected message {kind!r}"})
        except WebSocketDisconnect:
            pass
        finally:
            closed.set()
            proc_task.cancel()
            if session is not None:
                active.pop(session.id, None)

    # ------------------------------------------------------------- web client
    web = settings.web_dir
    if web.exists():
        app.mount("/static", StaticFiles(directory=str(web)), name="static")

        @app.get("/")
        def index() -> FileResponse:
            return FileResponse(str(web / "index.html"))

    return app


class _NullEngine:
    """Used only for developer sessions with simulated (typed) input when no engine is loaded."""
    from mateen_asr.engines.base import EngineInfo as _EI
    info = _EI(name="none", model="-", device="-", streaming="none", provides_confidence=False,
               provides_word_timestamps=False, notes="NO SPEECH RECOGNITION - simulated input only")

    def transcribe(self, audio):  # noqa: D401
        return []
