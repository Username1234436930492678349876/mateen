from mateen_core.normalize import (
    is_separator,
    merge_proclitics,
    normalize_word,
    number_equivalent,
    strip_diacritics,
    tokenize_asr,
    tokenize_display,
)


def test_tashkeel_removed():
    assert normalize_word("وَبَعْدُ،") == "وبعد"
    assert normalize_word("غالبًا") == normalize_word("غالباً") == "غالبا"


def test_dagger_alef_and_tatweel():
    assert normalize_word("الرَّحْمٰنِ") == "الرحمن"
    assert normalize_word("الحمـــد") == "الحمد"


def test_alef_hamza_folding():
    for v in ("أركان", "إركان", "آركان", "ٱركان", "اركان"):
        assert normalize_word(v) == "اركان"


def test_taa_marbuta_and_alef_maqsura():
    assert normalize_word("خمسة") == normalize_word("خمسه")
    assert normalize_word("على") == normalize_word("علي")


def test_hamza_seats():
    assert normalize_word("مسؤول") == normalize_word("مسوول")
    assert normalize_word("مسئول") == normalize_word("مسيول")


def test_persian_lookalikes():
    assert normalize_word("کتاب") == "كتاب"
    assert normalize_word("فی") == "في"


def test_presentation_forms():
    # U+FEFB = lam-alef ligature
    assert normalize_word("ﻻ") == "لا"


def test_punctuation_and_separators():
    assert normalize_word("(فصل)") == "فصل"
    assert normalize_word("خمسة:") == "خمسه"
    assert is_separator("…") and is_separator("*") and is_separator("،")
    assert tokenize_display("قال … وقال * ثم") == ["قال", "وقال", "ثم"]


def test_genuine_differences_are_not_hidden():
    # A missing conjunction, a different pronoun or a different word must stay different.
    assert normalize_word("وأشهد") != normalize_word("أشهد")
    assert normalize_word("عليه") != normalize_word("عليهم")
    assert normalize_word("بالله") != normalize_word("لله")
    assert normalize_word("الصلاة") != normalize_word("الصلوات")


def test_display_text_untouched():
    s = "وبعدُ، فهذه"
    tokenize_display(s)
    assert s == "وبعدُ، فهذه"
    assert strip_diacritics("بِسْمِ") == "بسم"


def test_asr_proclitic_merge_and_fillers():
    assert tokenize_asr("و الله امم أعلم") == ["والله", "اعلم"]
    assert merge_proclitics(["ب", "سم"]) == ["بسم"]


def test_numbers():
    assert number_equivalent("5", "خمسه")
    assert number_equivalent("6", "سته")
    assert not number_equivalent("5", "سته")
    assert normalize_word("٥") == "5"
