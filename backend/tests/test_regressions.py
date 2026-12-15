"""Regression tests for bugs found while preparing the open-source release (2026-12)."""
from __future__ import annotations

import gc
import logging
import weakref
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mateen_core.align import IncrementalAligner
from mateen_server.app import _host_name, _RedactTokenFilter, create_app
from mateen_server.config import ROOT, Settings


def test_aligner_is_garbage_collected_after_use():
    """functools.lru_cache on methods kept every session's aligner alive (memory leak)."""
    al = IncrementalAligner(["بسم", "الله", "الرحمن", "الرحيم"])
    al.match_costs("الله")
    al._pair_sim_row("بسمالله")
    ref = weakref.ref(al)
    del al
    gc.collect()
    assert ref() is None


def test_aligner_memo_returns_same_costs():
    al = IncrementalAligner(["بسم", "الله", "الرحمن"])
    first = al.match_costs("الله").copy()
    assert (al.match_costs("الله") == first).all()
    assert first[1] == 0.0


@pytest.mark.parametrize("header,expected", [
    ("127.0.0.1:8765", "127.0.0.1"),
    ("localhost", "localhost"),
    ("[::1]:8765", "[::1]"),
    ("Evil.Example:8765", "evil.example"),
])
def test_host_name_parsing(header, expected):
    assert _host_name(header) == expected


@pytest.fixture()
def client(tmp_path: Path):
    s = Settings(data_dir=tmp_path / "ud", engine="none")
    with TestClient(create_app(s)) as c:
        c.token = s.ensure_token()
        yield c


def test_bootstrap_rejects_foreign_host_header(client):
    """DNS rebinding: a page on evil.example resolved to 127.0.0.1 must not obtain the token."""
    r = client.get("/api/bootstrap", headers={"host": "evil.example:8765"})
    assert r.status_code == 403
    assert "token" not in r.json()


def test_bootstrap_accepts_localhost_host_header(client):
    r = client.get("/api/bootstrap", headers={"host": "localhost:8765"})
    assert r.status_code == 200 and r.json()["token"] == client.token


def test_empty_or_wrong_token_rejected(client):
    assert client.get("/api/library", headers={"x-mateen-token": ""}).status_code == 401
    assert client.get("/api/library?token=").status_code == 401
    assert client.get("/api/library", headers={"x-mateen-token": client.token + "x"}).status_code == 401
    assert client.get("/api/library", headers={"x-mateen-token": client.token}).status_code == 200


def test_access_log_redacts_token():
    rec = logging.LogRecord("uvicorn.access", logging.INFO, __file__, 1, '%s - "%s %s HTTP/%s" %d',
                            ("127.0.0.1:5000", "GET", "/ws/recite?token=SECRET123&x=1", "1.1", 101), None)
    _RedactTokenFilter().filter(rec)
    line = rec.getMessage()
    assert "SECRET123" not in line and "token=***" in line and "x=1" in line


def test_default_model_dir_is_project_models_folder(monkeypatch):
    """Running `python -m mateen_server` directly used to ignore ./models and re-download 1.6 GB."""
    monkeypatch.delenv("MATEEN_MODEL_DIR", raising=False)
    assert Settings.from_env().model_dir == ROOT / "models"
    monkeypatch.setenv("MATEEN_MODEL_DIR", "D:/elsewhere")
    assert Settings.from_env().model_dir == Path("D:/elsewhere")


@pytest.mark.skipif(__import__("sys").platform != "win32", reason="Windows DLL search path only")
def test_nvidia_dll_dirs_not_added_twice(tmp_path, monkeypatch):
    """The same site-packages folder was listed twice, so every CUDA DLL dir was added twice."""
    import os

    import mateen_asr.cuda_windows as cw

    (tmp_path / "nvidia" / "cublas" / "bin").mkdir(parents=True)
    monkeypatch.setattr(cw, "_done", False)
    monkeypatch.setattr(cw.site, "getsitepackages", lambda: [str(tmp_path), str(tmp_path)])
    monkeypatch.setattr(cw.site, "getusersitepackages", lambda: str(tmp_path / "missing"))
    monkeypatch.setattr(cw.sys, "prefix", str(tmp_path / "missing"))
    monkeypatch.setattr(cw.os, "add_dll_directory", lambda p: None, raising=False)
    monkeypatch.setenv("PATH", os.environ.get("PATH", ""))
    added = cw.add_nvidia_dll_dirs()
    assert len(added) == 1


def test_debug_ops_label_substitutions():
    """The debug table showed a substituted word as plain "match"; ops now carry the comparison."""
    from mateen_core.matn import load_matn
    from mateen_core.tracker import RecitationTracker, hyp_words_from_text

    m = load_matn(ROOT / "data" / "matn" / "bayquniyya.json")
    t = RecitationTracker(m.words[:17])
    t.add_committed(hyp_words_from_text("أبدأ بالحمد مصليا على محمد خير نبي أرسلا وذي من أنواع الحديث"))
    ops = {o["heard"]: o["q"] for o in t.snapshot()["ops"]}
    assert ops["أنواع"] == "sub"
    assert ops["بالحمد"] == "exact"


def test_env_file_loading(tmp_path, monkeypatch):
    from mateen_server.config import load_env_file

    for k in ("MATEEN_PORT", "MATEEN_MODEL"):   # setenv first so pytest restores them afterwards
        monkeypatch.setenv(k, "placeholder")
        monkeypatch.delenv(k)
    monkeypatch.setenv("MATEEN_DEVICE", "cuda")
    f = tmp_path / ".env"
    f.write_text("# comment\nMATEEN_PORT=9001\nMATEEN_MODEL='small'\nMATEEN_DEVICE=cpu\nOTHER=1\nbroken line\n",
                 encoding="utf-8")
    keys = load_env_file(f)
    assert sorted(keys) == ["MATEEN_MODEL", "MATEEN_PORT"]
    s = Settings.from_env()
    assert (s.port, s.model, s.device) == (9001, "small", "cuda")   # real environment wins
    assert "OTHER" not in keys
    assert load_env_file(tmp_path / "missing.env") == []
