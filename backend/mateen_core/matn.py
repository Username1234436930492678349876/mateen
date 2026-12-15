"""Matn (scholarly text) data model, loader and passage selection.

File format: ``data/matn/<id>.json`` with ``"schema": "mateen.matn/1"`` - see
docs/DATA_FORMAT.md.  The authentic text lives in ``units[].text`` (prose paragraph) or
``units[].hemistichs`` (poetry).  Words, their stable IDs and normalized comparison keys are
derived deterministically from that text by :func:`build_words`; they are never edited by
hand.

Stable word id:  ``<unit_id>.w<n>`` (n = 1-based index of the word inside its unit).  It is
stable as long as the unit's authentic text is unchanged.
"""
from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .normalize import NORMALIZATION_VERSION, normalize_word, tokenize_display

SCHEMA = "mateen.matn/1"


@dataclass(frozen=True)
class Word:
    id: str            # stable id, e.g. "s1.u3.w7"
    index: int         # global order inside the matn (0-based)
    display: str       # authentic token exactly as written (with tashkeel/punctuation)
    norm: str          # comparison key
    unit_id: str
    section_id: str
    chapter_id: str
    hemistich: int | None = None  # 0/1 for poetry, None for prose
    unit_end: bool = False        # last word of a paragraph/verse


@dataclass
class Unit:
    id: str
    type: str                     # "paragraph" | "verse"
    text: str                     # authentic text (for verse: hemistichs joined with " … ")
    hemistichs: list[str] | None = None
    number: int | None = None     # verse number if the source numbers them
    words: list[Word] = field(default_factory=list)


@dataclass
class Section:
    id: str
    title_ar: str | None
    units: list[Unit]


@dataclass
class Chapter:
    id: str
    title_ar: str | None
    sections: list[Section]


@dataclass
class Matn:
    id: str
    meta: dict[str, Any]
    chapters: list[Chapter]
    words: list[Word]
    path: Path | None = None

    # -- lookup helpers ------------------------------------------------------------
    def word_index(self, word_id: str) -> int:
        idx = self._id_index.get(word_id)
        if idx is None:
            raise KeyError(f"unknown word id {word_id!r} in matn {self.id!r}")
        return idx

    def __post_init__(self) -> None:
        self._id_index = {w.id: w.index for w in self.words}

    def units(self) -> Iterable[Unit]:
        for ch in self.chapters:
            for sec in ch.sections:
                yield from sec.units

    def passage(self, start_word_id: str | None = None, end_word_id: str | None = None) -> list[Word]:
        start = self.word_index(start_word_id) if start_word_id else 0
        end = self.word_index(end_word_id) if end_word_id else len(self.words) - 1
        if end < start:
            start, end = end, start
        return self.words[start : end + 1]

    def summary(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title_ar": self.meta.get("title_ar"),
            "title_translit": self.meta.get("title_translit"),
            "author_ar": self.meta.get("author_ar"),
            "subject_ar": self.meta.get("subject_ar"),
            "form": self.meta.get("form"),
            "word_count": len(self.words),
            "verification": self.meta.get("verification", {}).get("status"),
            "user_imported": bool(self.meta.get("user_imported")),
        }

    def to_api(self) -> dict[str, Any]:
        """Full structure for clients (meta + chapters/sections/units + words)."""
        return {
            **{k: v for k, v in self.meta.items()},
            "id": self.id,
            "word_count": len(self.words),
            "chapters": [
                {
                    "id": ch.id,
                    "title_ar": ch.title_ar,
                    "sections": [
                        {
                            "id": s.id,
                            "title_ar": s.title_ar,
                            "units": [
                                {
                                    "id": u.id,
                                    "type": u.type,
                                    "number": u.number,
                                    "text": u.text,
                                    "hemistichs": u.hemistichs,
                                    "words": [
                                        {"id": w.id, "i": w.index, "d": w.display, "n": w.norm,
                                         "h": w.hemistich, "end": w.unit_end}
                                        for w in u.words
                                    ],
                                }
                                for u in s.units
                            ],
                        }
                        for s in ch.sections
                    ],
                }
                for ch in self.chapters
            ],
        }


class MatnError(ValueError):
    pass


def _unit_text(u: dict[str, Any]) -> tuple[str, list[str] | None]:
    hem = u.get("hemistichs")
    if hem:
        if not all(isinstance(h, str) and h.strip() for h in hem):
            raise MatnError(f"unit {u.get('id')}: empty hemistich")
        return " … ".join(h.strip() for h in hem), [h.strip() for h in hem]
    text = u.get("text")
    if not isinstance(text, str) or not text.strip():
        raise MatnError(f"unit {u.get('id')}: missing text")
    return text, None


def build_words(data: dict[str, Any]) -> tuple[list[Chapter], list[Word]]:
    chapters: list[Chapter] = []
    words: list[Word] = []
    seen_ids: set[str] = set()
    for ch in data.get("chapters", []):
        sections: list[Section] = []
        for sec in ch.get("sections", []):
            units: list[Unit] = []
            for u in sec.get("units", []):
                uid = u.get("id")
                if not uid or uid in seen_ids:
                    raise MatnError(f"missing or duplicate unit id {uid!r}")
                seen_ids.add(uid)
                text, hem = _unit_text(u)
                unit = Unit(id=uid, type=u.get("type", "verse" if hem else "paragraph"), text=text,
                            hemistichs=hem, number=u.get("number"))
                parts = [(i, h) for i, h in enumerate(hem)] if hem else [(None, text)]
                n = 0
                tokens: list[tuple[str, int | None]] = []
                for hi, part in parts:
                    for tok in tokenize_display(part):
                        tokens.append((tok, hi))
                for j, (tok, hi) in enumerate(tokens):
                    n += 1
                    w = Word(id=f"{uid}.w{n}", index=len(words), display=tok, norm=normalize_word(tok),
                             unit_id=uid, section_id=sec["id"], chapter_id=ch["id"], hemistich=hi,
                             unit_end=(j == len(tokens) - 1))
                    unit.words.append(w)
                    words.append(w)
                units.append(unit)
            sections.append(Section(id=sec["id"], title_ar=sec.get("title_ar"), units=units))
        chapters.append(Chapter(id=ch["id"], title_ar=ch.get("title_ar"), sections=sections))
    if not words:
        raise MatnError("matn contains no words")
    return chapters, words


def load_matn_dict(data: dict[str, Any], path: Path | None = None) -> Matn:
    if data.get("schema") != SCHEMA:
        raise MatnError(f"unsupported schema {data.get('schema')!r} (expected {SCHEMA})")
    if not data.get("id"):
        raise MatnError("matn id missing")
    chapters, words = build_words(data)
    meta = {k: v for k, v in data.items() if k not in ("chapters",)}
    meta["normalization_version"] = NORMALIZATION_VERSION
    return Matn(id=data["id"], meta=meta, chapters=chapters, words=words, path=path)


def load_matn(path: str | Path) -> Matn:
    p = Path(path)
    with p.open(encoding="utf-8") as f:
        data = json.load(f)
    return load_matn_dict(data, path=p)


class Library:
    """All matn files from one or more directories (bundled data + user imports)."""

    def __init__(self, *dirs: str | Path) -> None:
        self.dirs = [Path(d) for d in dirs]
        self.items: dict[str, Matn] = {}
        self.errors: dict[str, str] = {}
        self.reload()

    def reload(self) -> None:
        self.items.clear()
        self.errors.clear()
        for d in self.dirs:
            if not d.exists():
                continue
            for p in sorted(d.glob("*.json")):
                try:
                    m = load_matn(p)
                except (MatnError, json.JSONDecodeError, OSError) as e:
                    self.errors[str(p)] = str(e)
                    continue
                self.items[m.id] = m

    def get(self, matn_id: str) -> Matn:
        if matn_id not in self.items:
            raise KeyError(matn_id)
        return self.items[matn_id]

    def list(self) -> list[dict[str, Any]]:
        return [m.summary() for m in self.items.values()]
