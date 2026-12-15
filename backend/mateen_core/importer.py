"""Custom matn import: pasted text / TXT / structured JSON -> mateen.matn/1 document.

The user's wording is preserved exactly; only layout is interpreted:

TXT conventions (all optional):
    # Chapter title          -> new chapter
    ## Section title         -> new section
    blank line               -> paragraph break (prose)
    a line containing "..." / "…" / " * " / a TAB / "  -  " -> a verse (two hemistichs)

With ``mode="lines"`` every non-empty line becomes its own unit (useful for poetry without
separators or for numbered masā'il).
"""
from __future__ import annotations

import json
import re
import time
import unicodedata
from typing import Any

from .matn import SCHEMA, MatnError, load_matn_dict

MAX_IMPORT_CHARS = 2_000_000
_HEMISTICH_SPLIT = re.compile(r"\s*(?:\.\.\.|…|\s\*\s|\t|\s{2,}-\s{2,}|\s%~%\s)\s*")
_SLUG_RE = re.compile(r"[^a-z0-9_]+")


def _slug(title: str) -> str:
    base = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()
    base = _SLUG_RE.sub("_", base).strip("_")[:40]
    return f"user_{base or 'matn'}_{int(time.time())}"


def _clean(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("﻿", "")
    # strip control characters except newline/tab; the wording itself is untouched
    return "".join(ch for ch in text if ch in "\n\t" or unicodedata.category(ch)[0] != "C" or ch in "‌‍")


def parse_text(text: str, title: str, author: str | None = None, mode: str = "auto",
               form: str | None = None) -> dict[str, Any]:
    if len(text) > MAX_IMPORT_CHARS:
        raise MatnError("text too large")
    text = _clean(text)
    chapters: list[dict[str, Any]] = []
    cur_ch: dict[str, Any] | None = None
    cur_sec: dict[str, Any] | None = None
    para: list[str] = []
    n_unit = 0
    verses = 0

    def ensure_section() -> dict[str, Any]:
        nonlocal cur_ch, cur_sec
        if cur_ch is None:
            cur_ch = {"id": f"c{len(chapters) + 1}", "title_ar": None, "sections": []}
            chapters.append(cur_ch)
        if cur_sec is None:
            cur_sec = {"id": f"{cur_ch['id']}.s{len(cur_ch['sections']) + 1}", "title_ar": None, "units": []}
            cur_ch["sections"].append(cur_sec)
        return cur_sec

    def flush_para() -> None:
        nonlocal para, n_unit
        if para:
            sec = ensure_section()
            n_unit += 1
            sec["units"].append({"id": f"u{n_unit}", "type": "paragraph", "text": " ".join(para)})
            para = []

    for raw in text.split("\n"):
        line = raw.strip()
        if line.startswith("## "):
            flush_para()
            ensure_section()
            assert cur_ch is not None
            if cur_sec and not cur_sec["units"]:
                cur_sec["title_ar"] = line[3:].strip()
            else:
                cur_sec = {"id": f"{cur_ch['id']}.s{len(cur_ch['sections']) + 1}",
                           "title_ar": line[3:].strip(), "units": []}
                cur_ch["sections"].append(cur_sec)
            continue
        if line.startswith("# "):
            flush_para()
            cur_ch = {"id": f"c{len(chapters) + 1}", "title_ar": line[2:].strip(), "sections": []}
            chapters.append(cur_ch)
            cur_sec = None
            continue
        if not line:
            flush_para()
            continue
        parts = [p for p in _HEMISTICH_SPLIT.split(line) if p.strip()]
        is_verse = (mode in ("auto", "verses") and len(parts) == 2) and form != "prose"
        if is_verse:
            flush_para()
            sec = ensure_section()
            n_unit += 1
            verses += 1
            sec["units"].append({"id": f"u{n_unit}", "type": "verse", "number": verses,
                                 "hemistichs": [parts[0].strip(), parts[1].strip()]})
        elif mode == "lines":
            flush_para()
            sec = ensure_section()
            n_unit += 1
            sec["units"].append({"id": f"u{n_unit}", "type": "paragraph", "text": line})
        else:
            para.append(line)
    flush_para()
    chapters = [c for c in chapters if any(s["units"] for s in c["sections"])]
    for c in chapters:
        c["sections"] = [s for s in c["sections"] if s["units"]]
    data = {
        "schema": SCHEMA,
        "id": _slug(title),
        "title_ar": title.strip() or "نص مستورد",
        "author_ar": (author or "").strip() or None,
        "form": form or ("poetry" if verses and verses >= n_unit / 2 else "prose"),
        "user_imported": True,
        "edition": {"base": "Imported by the user"},
        "sources": [{"id": "user", "kind": "user import"}],
        "verification": {"status": "user-provided",
                         "note": "Text supplied by the user; Mateen did not verify it."},
        "chapters": chapters,
    }
    load_matn_dict(data)   # validate
    return data


def parse_json(content: str) -> dict[str, Any]:
    if len(content) > MAX_IMPORT_CHARS:
        raise MatnError("file too large")
    try:
        data = json.loads(content)
    except json.JSONDecodeError as e:
        raise MatnError(f"invalid JSON: {e}") from e
    if not isinstance(data, dict):
        raise MatnError("JSON root must be an object")
    data.setdefault("schema", SCHEMA)
    data["id"] = data.get("id") if re.fullmatch(r"[a-z0-9_]{3,60}", str(data.get("id", ""))) else \
        _slug(str(data.get("title_ar", "matn")))
    if not data["id"].startswith("user_"):
        data["id"] = "user_" + data["id"]
    data["user_imported"] = True
    data.setdefault("verification", {"status": "user-provided"})
    load_matn_dict(data)
    return data
