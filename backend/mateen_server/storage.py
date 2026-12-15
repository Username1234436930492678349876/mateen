"""Local SQLite storage: sessions, mistakes, spaced repetition.  Nothing leaves the machine."""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY, text_id TEXT NOT NULL, start_word TEXT, end_word TEXT,
    started REAL, ended REAL, simulated INTEGER DEFAULT 0, results TEXT, audio_file TEXT
);
CREATE TABLE IF NOT EXISTS mistakes (
    id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT, text_id TEXT, word_id TEXT,
    expected TEXT, heard TEXT, state TEXT, type TEXT, ts REAL
);
CREATE INDEX IF NOT EXISTS mistakes_text ON mistakes(text_id, word_id);
CREATE TABLE IF NOT EXISTS srs (
    text_id TEXT, start_word TEXT, end_word TEXT, label TEXT,
    ease REAL DEFAULT 2.5, interval_days REAL DEFAULT 0, reps INTEGER DEFAULT 0,
    lapses INTEGER DEFAULT 0, due REAL, last_score REAL, updated REAL,
    PRIMARY KEY (text_id, start_word, end_word)
);
"""


def quality_from_results(r: dict[str, Any]) -> int:
    """SM-2 quality (0-5) from a session result. Uncertain words don't lower the grade."""
    acc = r.get("accuracy")
    if acc is None:
        return 0
    if r.get("hints_used", 0) > 0:
        acc = min(acc, 0.89)
    if acc >= 0.98:
        return 5
    if acc >= 0.92:
        return 4
    if acc >= 0.85:
        return 3
    if acc >= 0.7:
        return 2
    return 1


def sm2(ease: float, interval: float, reps: int, q: int) -> tuple[float, float, int]:
    if q < 3:
        return max(1.3, ease - 0.2), 0.0, 0          # failed: due again immediately
    reps += 1
    interval = 1.0 if reps == 1 else (3.0 if reps == 2 else interval * ease)
    ease = max(1.3, ease + 0.1 - (5 - q) * (0.08 + (5 - q) * 0.02))
    return ease, interval, reps


class Storage:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._lock = threading.Lock()
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.executescript(SCHEMA_SQL)
        self._db.commit()

    def _q(self, sql: str, args: tuple = ()) -> list[sqlite3.Row]:
        with self._lock:
            cur = self._db.execute(sql, args)
            rows = cur.fetchall()
            self._db.commit()
            return rows

    # ------------------------------------------------------------ sessions
    def save_session(self, sid: str, text_id: str, start_word: str, end_word: str, started: float,
                     results: dict[str, Any], unit_spans: list[tuple[str, str, str]]) -> None:
        now = time.time()
        self._q("INSERT OR REPLACE INTO sessions VALUES (?,?,?,?,?,?,?,?,?)",
                (sid, text_id, start_word, end_word, started, now, int(bool(results.get("simulated_input"))),
                 json.dumps(results, ensure_ascii=False), results.get("audio_file")))
        if results.get("simulated_input"):
            return   # simulated (typed) sessions never feed revision statistics
        for m in results.get("mistakes", []):
            self._q("INSERT INTO mistakes (session_id,text_id,word_id,expected,heard,state,type,ts) "
                    "VALUES (?,?,?,?,?,?,?,?)",
                    (sid, text_id, m["word_id"], m["expected"], m.get("heard"), m["state"], m.get("type"), now))
        self._update_srs(text_id, start_word, end_word, "passage", quality_from_results(results))
        # each unit (paragraph / verse) that contained a confirmed or hinted mistake becomes a
        # focused revision item due now
        for (s, e, label) in unit_spans:
            self._update_srs(text_id, s, e, label, 1)

    def _update_srs(self, text_id: str, s: str, e: str, label: str, q: int) -> None:
        rows = self._q("SELECT * FROM srs WHERE text_id=? AND start_word=? AND end_word=?", (text_id, s, e))
        ease, interval, reps, lapses = (2.5, 0.0, 0, 0)
        if rows:
            r = rows[0]
            ease, interval, reps, lapses = r["ease"], r["interval_days"], r["reps"], r["lapses"]
        ease, interval, reps2 = sm2(ease, interval, reps, q)
        lapses += 1 if q < 3 else 0
        due = time.time() + interval * 86400
        self._q("INSERT OR REPLACE INTO srs VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (text_id, s, e, label, ease, interval, reps2, lapses, due, q, time.time()))

    def list_sessions(self, text_id: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        if text_id:
            rows = self._q("SELECT * FROM sessions WHERE text_id=? ORDER BY started DESC LIMIT ?", (text_id, limit))
        else:
            rows = self._q("SELECT * FROM sessions ORDER BY started DESC LIMIT ?", (limit,))
        out = []
        for r in rows:
            d = dict(r)
            d["results"] = json.loads(d["results"] or "{}")
            out.append(d)
        return out

    def get_session(self, sid: str) -> dict[str, Any] | None:
        rows = self._q("SELECT * FROM sessions WHERE id=?", (sid,))
        if not rows:
            return None
        d = dict(rows[0])
        d["results"] = json.loads(d["results"] or "{}")
        return d

    def delete_session(self, sid: str) -> str | None:
        rows = self._q("SELECT audio_file FROM sessions WHERE id=?", (sid,))
        self._q("DELETE FROM mistakes WHERE session_id=?", (sid,))
        self._q("DELETE FROM sessions WHERE id=?", (sid,))
        return rows[0]["audio_file"] if rows else None

    def delete_all(self) -> list[str]:
        files = [r["audio_file"] for r in self._q("SELECT audio_file FROM sessions") if r["audio_file"]]
        self._q("DELETE FROM mistakes")
        self._q("DELETE FROM sessions")
        self._q("DELETE FROM srs")
        return files

    # ------------------------------------------------------------ analysis
    def mistakes(self, text_id: str | None = None, limit: int = 500) -> list[dict[str, Any]]:
        if text_id:
            rows = self._q("SELECT * FROM mistakes WHERE text_id=? ORDER BY ts DESC LIMIT ?", (text_id, limit))
        else:
            rows = self._q("SELECT * FROM mistakes ORDER BY ts DESC LIMIT ?", (limit,))
        return [dict(r) for r in rows]

    def difficult_words(self, text_id: str, limit: int = 50) -> list[dict[str, Any]]:
        rows = self._q("SELECT word_id, expected, COUNT(*) n, SUM(state='incorrect') wrong, "
                       "SUM(state='hinted') hinted, MAX(ts) last FROM mistakes WHERE text_id=? "
                       "GROUP BY word_id ORDER BY n DESC, last DESC LIMIT ?", (text_id, limit))
        return [dict(r) for r in rows]

    def revision_due(self, now: float | None = None) -> list[dict[str, Any]]:
        now = now or time.time()
        rows = self._q("SELECT * FROM srs ORDER BY due ASC")
        out = []
        for r in rows:
            d = dict(r)
            d["is_due"] = d["due"] <= now
            d["due_iso"] = datetime.fromtimestamp(d["due"], tz=timezone.utc).isoformat()
            out.append(d)
        return out

    def progress(self) -> list[dict[str, Any]]:
        rows = self._q("SELECT text_id, COUNT(*) sessions, MAX(ended) last FROM sessions "
                       "WHERE simulated=0 GROUP BY text_id")
        out = []
        for r in rows:
            d = dict(r)
            sess = self.list_sessions(d["text_id"], 20)
            accs = [s["results"].get("accuracy") for s in sess if s["results"].get("accuracy") is not None
                    and not s["simulated"]]
            d["recent_accuracy"] = accs[:10]
            d["words_recited"] = sum(s["results"].get("words_attempted", 0) for s in sess if not s["simulated"])
            out.append(d)
        return out
