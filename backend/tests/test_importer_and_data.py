import json

import pytest
from conftest import ROOT

from mateen_core.importer import parse_json, parse_text
from mateen_core.matn import MatnError, load_matn, load_matn_dict


def test_import_preserves_wording_exactly():
    src = "وَبَعْدُ، فهذه   مسائلُ مختصرة.\nمن عرفها"
    d = parse_text(src, "نص")
    u = d["chapters"][0]["sections"][0]["units"][0]
    assert u["text"] == "وَبَعْدُ، فهذه   مسائلُ مختصرة. من عرفها"     # internal spacing kept
    m = load_matn_dict(d)
    assert [w.display for w in m.words][:2] == ["وَبَعْدُ،", "فهذه"]


def test_import_poetry_lines_mode():
    d = parse_text("أبدأ بالحمد مصليا على * محمد خير نبي أرسلا\nوذي من أقسام الحديث عده * وكل واحد أتى وحده",
                   "منظومة")
    units = d["chapters"][0]["sections"][0]["units"]
    assert [u["type"] for u in units] == ["verse", "verse"] and d["form"] == "poetry"
    d2 = parse_text("مسألة أولى\nمسألة ثانية", "مسائل", mode="lines")
    assert len(d2["chapters"][0]["sections"][0]["units"]) == 2


def test_import_rejects_empty_and_bad_json():
    with pytest.raises(MatnError):
        parse_text("   \n  ", "x")
    with pytest.raises(MatnError):
        parse_json("{not json")
    with pytest.raises(MatnError):
        parse_json("[]")


def test_json_import_roundtrip():
    d = parse_text("نص للتجربة", "تجربة")
    d2 = parse_json(json.dumps(d, ensure_ascii=False))
    assert d2["id"].startswith("user_") and load_matn_dict(d2).words[0].display == "نص"


def test_bundled_data_integrity():
    for p in (ROOT / "data" / "matn").glob("*.json"):
        raw = json.loads(p.read_text(encoding="utf-8"))
        m = load_matn(p)
        assert m.meta.get("sources"), p
        assert m.meta.get("verification", {}).get("status"), p
        assert m.meta.get("rights"), p
        ids = [w.id for w in m.words]
        assert len(ids) == len(set(ids))
        # variants reference real word ids
        for v in raw.get("variants", []):
            for wid in v["word_ids"]:
                m.word_index(wid)


def test_risala_is_only_verified_text(risala):
    # Guard against anyone "completing" the primary text without evidence.
    assert risala.meta["verification"]["status"] == "partial"
    assert len(risala.words) == 31
    assert risala.words[0].display == "وبعدُ،"
    assert risala.words[-1].display == "خمسة:"


def test_bayquniyya_structure(bayquniyya):
    units = list(bayquniyya.units())
    assert len(units) == 34 and all(u.type == "verse" and len(u.hemistichs) == 2 for u in units)
    v2 = [w for w in bayquniyya.words if w.unit_id == "v2"]
    assert v2[-1].display == "وحده"    # base witness; the other witness reads «وعده» (recorded variant)
