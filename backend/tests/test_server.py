import json

import numpy as np
import pytest
from conftest import ROOT
from fastapi.testclient import TestClient

from mateen_asr.engines.scripted import ScriptedEngine
from mateen_server.app import create_app
from mateen_server.config import Settings


@pytest.fixture
def client(tmp_path):
    s = Settings(data_dir=tmp_path / "userdata", matn_dir=ROOT / "data" / "matn", web_dir=ROOT / "web")
    app = create_app(s, engine_override=ScriptedEngine([]))
    with TestClient(app) as c:
        c.token = s.ensure_token()
        c.headers.update({"x-mateen-token": c.token})
        yield c


def recv_until(ws, kind, limit=50):
    for _ in range(limit):
        m = json.loads(ws.receive_text())
        if m["type"] == kind:
            return m
    raise AssertionError(f"no {kind} message")


def test_auth_required(client):
    r = client.get("/api/library", headers={"x-mateen-token": "wrong"})
    assert r.status_code == 401
    assert client.get("/api/health").status_code == 200


def test_bootstrap_only_loopback(client):
    r = client.get("/api/bootstrap", headers={"host": "127.0.0.1:8765"})  # peer "testclient" = local
    assert r.json()["token"] == client.token


def test_library_and_matn(client):
    lib = client.get("/api/library").json()
    ids = {m["id"] for m in lib}
    assert {"risala_jamia", "bayquniyya", "safinat_naja"} <= ids
    m = client.get("/api/matn/risala_jamia").json()
    assert m["verification"]["status"] == "partial"
    w = m["chapters"][0]["sections"][0]["units"][0]["words"][0]
    assert w["id"] == "intro.u1.w1" and w["d"] == "وبعدُ،"


def test_import_preview_and_confirm(client):
    txt = "# باب\n## فصل\nسطر أول من النص\nتكملة الفقرة\n\nفقرة ثانية\nبيت أول … عجزه هنا"
    r = client.post("/api/import/preview", json={"format": "text", "content": txt, "title": "اختبار"})
    assert r.status_code == 200, r.text
    data = r.json()["matn"]
    units = data["chapters"][0]["sections"][0]["units"]
    assert units[0]["text"] == "سطر أول من النص تكملة الفقرة"
    assert units[2]["type"] == "verse" and units[2]["hemistichs"] == ["بيت أول", "عجزه هنا"]
    r2 = client.post("/api/import/confirm", json={"matn": data})
    assert r2.status_code == 200
    assert data["id"] in {m["id"] for m in client.get("/api/library").json()}
    assert client.delete(f"/api/matn/{data['id']}").status_code == 200
    assert client.delete("/api/matn/risala_jamia").status_code == 400


def test_ws_session_with_simulated_text_and_results(client):
    with client.websocket_connect(f"/ws/recite?token={client.token}") as ws:
        ws.send_text(json.dumps({"type": "start", "text_id": "risala_jamia",
                                 "start_word_id": "intro.u1.w1", "end_word_id": "intro.u1.w10",
                                 "settings": {"debug": True}}))
        ready = recv_until(ws, "ready")
        assert len(ready["words"]) == 10
        ws.send_bytes(np.zeros(3200, dtype="<i2").tobytes())       # silence: accepted, no output
        ws.send_text(json.dumps({"type": "debug_text", "text": "وبعد فهذه مسائل مفصلة من بعض"}))
        up = recv_until(ws, "update")
        assert up["debug"]["simulated_input"] is True
        ws.send_text(json.dumps({"type": "hint"}))
        h = recv_until(ws, "update")
        assert h["hint"]["i"] == 6
        ws.send_text(json.dumps({"type": "stop"}))
        res = recv_until(ws, "results")["results"]
        assert res["substitutions"] == 1 and res["simulated_input"] is True
    sessions = client.get("/api/sessions").json()
    assert len(sessions) == 1 and sessions[0]["simulated"] == 1
    assert client.get("/api/mistakes").json() == []      # simulated sessions don't feed revision
    assert client.delete("/api/sessions").status_code == 200
    assert client.get("/api/sessions").json() == []


def test_ws_rejects_bad_token(client):
    from starlette.websockets import WebSocketDisconnect
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws/recite?token=nope") as ws:
            ws.receive_text()


def test_storage_srs_and_revision(tmp_path):
    from mateen_server.storage import Storage, quality_from_results
    st = Storage(tmp_path / "db.sqlite")
    res = {"accuracy": 0.8, "hints_used": 0, "mistakes": [
        {"i": 3, "word_id": "u1.w4", "expected": "x", "heard": "y", "state": "incorrect", "type": "substitution"}]}
    st.save_session("s1", "t", "u1.w1", "u2.w5", 0.0, res, [("u1.w1", "u1.w9", "unit u1")])
    rev = st.revision_due()
    assert {(r["start_word"], r["end_word"]) for r in rev} == {("u1.w1", "u2.w5"), ("u1.w1", "u1.w9")}
    assert any(r["is_due"] for r in rev)
    assert st.difficult_words("t")[0]["word_id"] == "u1.w4"
    assert quality_from_results({"accuracy": 0.99, "hints_used": 1}) == 3
