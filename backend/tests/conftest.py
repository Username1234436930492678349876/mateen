import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
sys.path.insert(0, str(BACKEND))

from mateen_core.matn import load_matn  # noqa: E402
from mateen_core.normalize import strip_diacritics  # noqa: E402


@pytest.fixture(scope="session")
def risala():
    return load_matn(ROOT / "data" / "matn" / "risala_jamia.json")


@pytest.fixture(scope="session")
def safina():
    return load_matn(ROOT / "data" / "matn" / "safinat_naja.json")


@pytest.fixture(scope="session")
def bayquniyya():
    return load_matn(ROOT / "data" / "matn" / "bayquniyya.json")


def plain(words):
    """What a perfect ASR would output for these reference words (no tashkeel)."""
    return " ".join(strip_diacritics(w.display) for w in words)
