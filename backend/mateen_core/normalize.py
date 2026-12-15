"""Arabic normalization for Mateen.

Two representations are kept for every word and they never mix:

* ``display``  - the authentic text exactly as stored in the matn file.  Never altered.
* ``norm``     - a comparison key derived from ``display`` (and from ASR output) by the
                 functions in this module.

The policy is documented in docs/NORMALIZATION.md.  In short:

IGNORED (removed before comparison - never reported as errors)
    tashkeel (harakat, tanween, shadda, sukun), dagger alef, Quranic annotation marks,
    tatweel, punctuation, presentation-form ligatures, Persian/Urdu look-alike letters.

FOLDED (treated as identical - these are spelling conventions that ASR systems output
inconsistently and that do not reflect what a reciter said)
    أ إ آ ٱ ا  -> ا        ى -> ي       ة -> ه        ؤ -> و        ئ -> ي

TOLERATED (handled by the alignment layer, never here): near-miss spellings become
"uncertain" rather than "incorrect" depending on similarity and ASR confidence.

ERRORS: everything else - a different word, a missing or added conjunction/particle,
a different root, a missing word.

Bump NORMALIZATION_VERSION whenever the output of :func:`normalize_word` changes, because
generated word lists in data/matn/*.json record the version they were built with.
"""
from __future__ import annotations

import re
import unicodedata

NORMALIZATION_VERSION = 1

# --- character classes -------------------------------------------------------------
# Harakat, tanween, shadda, sukun, plus extended marks U+0610-U+061A and U+0653-U+065F.
_DIACRITICS = (
    "ؐ-ؚ"  # honorific/Quranic small marks
    "ً-ٟ"  # fathatan .. wavy hamza below (harakat, shadda, sukun, madda, ...)
    "ٰ"         # superscript (dagger) alef
    "ۖ-ۜ"  # Quranic annotation small high ligatures
    "۟-ۨ"  # Quranic small high/low marks
    "۪-ۭ"
    "࣓-ࣿ"  # Arabic extended-A marks
)
_DIACRITICS_RE = re.compile(f"[{_DIACRITICS}]")
_TATWEEL = "ـ"

# Anything that is not an Arabic letter, a Latin letter or a digit is stripped from the
# comparison key.  (Latin is kept so that stray ASR output is visible in debug output.)
_ARABIC_LETTERS = "ء-غف-يٱ-ۓە"
_KEEP_RE = re.compile(f"[^{_ARABIC_LETTERS}A-Za-z0-9٠-٩۰-۹]")

_FOLD_MAP = str.maketrans({
    "أ": "ا",  # أ
    "إ": "ا",  # إ
    "آ": "ا",  # آ
    "ٱ": "ا",  # ٱ alef wasla
    "ٲ": "ا",
    "ٳ": "ا",
    "ى": "ي",  # ى alef maqsura -> ي
    "ة": "ه",  # ة taa marbuta -> ه (pausal pronunciation; ASR confuses them)
    "ؤ": "و",  # ؤ -> و
    "ئ": "ي",  # ئ -> ي
    # Persian / Urdu look-alikes that Whisper occasionally emits
    "ک": "ك",  # ک -> ك
    "ی": "ي",  # ی -> ي
    "ے": "ي",  # ے -> ي
    "ہ": "ه",  # ہ -> ه
    "ھ": "ه",  # ھ -> ه
    "ە": "ه",  # ە -> ه
    # Eastern Arabic-Indic / Persian digits -> ASCII digits
    "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4",
    "٥": "5", "٦": "6", "٧": "7", "٨": "8", "٩": "9",
    "۰": "0", "۱": "1", "۲": "2", "۳": "3", "۴": "4",
    "۵": "5", "۶": "6", "۷": "7", "۸": "8", "۹": "9",
})

# Hemistich / verse separators and similar tokens that are layout, not words.
_SEPARATOR_TOKENS = {"...", "…", "*", "**", "***", "-", "–", "—", "|", "||", "/", "%~%", "~~"}

# Hesitation fillers commonly emitted by ASR.  Compared after normalization.
# STRICT fillers are never Arabic words.  SOFT fillers collide with real words after
# folding (e.g. "ام" is also «أم» "or", "اه" is «آه»), so they are only dropped when the
# word does not occur in the passage being recited (see is_filler(..., vocab=...)).
STRICT_FILLERS = frozenset({"ااه", "اااه", "امم", "اممم", "مم", "ممم", "اا", "ااا", "ءء", "همم", "اوه", "ااام"})
SOFT_FILLERS = frozenset({"اه", "ام", "ه"})
FILLERS = STRICT_FILLERS | SOFT_FILLERS

# Digits (as ASR may output them) -> normalized spellings they can stand for.
NUMBER_WORDS = {
    "0": {"صفر"},
    "1": {"واحد", "واحده", "احد", "احدي"},
    "2": {"اثنان", "اثنين", "اثنتان", "اثنتين", "اثنا", "اثني"},
    "3": {"ثلاث", "ثلاثه"},
    "4": {"اربع", "اربعه"},
    "5": {"خمس", "خمسه"},
    "6": {"ست", "سته"},
    "7": {"سبع", "سبعه"},
    "8": {"ثمان", "ثماني", "ثمانيه"},
    "9": {"تسع", "تسعه"},
    "10": {"عشر", "عشره"},
}

_SINGLE_LETTER_PROCLITICS = frozenset({"و", "ف", "ب", "ل", "ك"})


def _fold_presentation_forms(text: str) -> str:
    # NFKC only on Arabic presentation forms (FB50-FDFF, FE70-FEFF) to avoid touching
    # anything else (e.g. NFKC would also rewrite some punctuation we don't care about).
    if not any("ﭐ" <= ch <= "﷿" or "ﹰ" <= ch <= "﻿" for ch in text):
        return text
    return "".join(
        unicodedata.normalize("NFKC", ch) if ("ﭐ" <= ch <= "﷿" or "ﹰ" <= ch <= "﻿") else ch
        for ch in text
    )


def strip_diacritics(text: str) -> str:
    """Remove tashkeel and tatweel only.  Letters are untouched."""
    text = unicodedata.normalize("NFC", text)
    text = _DIACRITICS_RE.sub("", text)
    return text.replace(_TATWEEL, "")


def normalize_word(token: str) -> str:
    """Comparison key for a single token (display word or ASR word)."""
    t = _fold_presentation_forms(token)
    t = strip_diacritics(t)
    t = t.translate(_FOLD_MAP)
    t = _KEEP_RE.sub("", t)
    return t


def is_separator(token: str) -> bool:
    stripped = token.strip()
    return stripped in _SEPARATOR_TOKENS or normalize_word(stripped) == ""


def tokenize_display(text: str) -> list[str]:
    """Split authentic text into display tokens (whitespace split, separators dropped).

    Punctuation stays attached to its word in the display token, so the UI shows the
    text exactly as written; it is ignored in the comparison key.
    """
    out: list[str] = []
    for raw in text.split():
        if is_separator(raw):
            continue
        out.append(raw)
    return out


def tokenize_asr(text: str) -> list[str]:
    """Tokenize ASR output into normalized words.

    * fillers are dropped,
    * a standalone single-letter proclitic (و ف ب ل ك) is joined to the next token,
      because ASR sometimes writes "و الله" for "والله".
    """
    toks = [normalize_word(t) for t in text.split()]
    toks = [t for t in toks if t]
    return merge_proclitics([t for t in toks if not is_filler(t)])


def merge_proclitics(norm_tokens: list[str]) -> list[str]:
    out: list[str] = []
    i = 0
    while i < len(norm_tokens):
        t = norm_tokens[i]
        if t in _SINGLE_LETTER_PROCLITICS and i + 1 < len(norm_tokens):
            out.append(t + norm_tokens[i + 1])
            i += 2
            continue
        out.append(t)
        i += 1
    return out


def is_filler(norm: str, vocab: frozenset[str] | set[str] | None = None) -> bool:
    """True for hesitation sounds.  Soft fillers are kept if they are words of the passage."""
    if norm in STRICT_FILLERS:
        return True
    if norm in SOFT_FILLERS:
        return vocab is None or norm not in vocab
    return False


def number_equivalent(hyp_norm: str, ref_norm: str) -> bool:
    """True if an ASR digit string stands for the reference number word (also with و-)."""
    if not hyp_norm.isdigit():
        return False
    forms = NUMBER_WORDS.get(hyp_norm)
    if not forms:
        return False
    return ref_norm in forms or (ref_norm.startswith("و") and ref_norm[1:] in forms)
