"""Alignment-engine tests.  All transcripts here are synthetic TEXT (no audio)."""
import pytest
from conftest import plain

from mateen_core.normalize import strip_diacritics
from mateen_core.tracker import (
    CORRECT,
    HIDDEN,
    HINTED,
    INCORRECT,
    PENDING,
    SELF_CORRECTED,
    SKIPPED,
    UNCERTAIN,
    HypWord,
    RecitationTracker,
    TrackerConfig,
    hyp_words_from_text,
)


def run(passage, text, finalize=True, cfg=None, prob=1.0):
    t = RecitationTracker(passage, cfg)
    t.add_committed(hyp_words_from_text(text, prob=prob))
    if finalize:
        t.finalize()
    return t, t.snapshot()


def states(snap):
    return [w["s"] for w in snap["words"]]


def non_correct(snap):
    return {w["i"]: w for w in snap["words"] if w["s"] != CORRECT}


@pytest.fixture
def p_safina(safina):
    # "(فصل) أركان الإيمان ستة: ..." through "(فصل) ومعنى لاإله إلاالله ..."
    return safina.passage("p2.w1", "p4.w14")


@pytest.fixture
def p_risala(risala):
    return risala.passage()


def idx_of(passage, display_plain, nth=0):
    hits = [i for i, w in enumerate(passage) if strip_diacritics(w.display).strip("،:.") == display_plain]
    return hits[nth]


# ------------------------------------------------------------- basic cases
def test_perfect_recitation_risala(p_risala):
    t, s = run(p_risala, plain(p_risala))
    assert all(x == CORRECT for x in states(s))
    r = t.results()
    assert r["accuracy"] == 1.0 and r["coverage"] == 1.0


def test_single_substitution(p_risala):
    text = plain(p_risala).replace("مختصرة", "مفصلة")
    t, s = run(p_risala, text)
    bad = non_correct(s)
    i = idx_of(p_risala, "مختصرة")
    assert list(bad) == [i]
    assert bad[i]["s"] == INCORRECT and bad[i]["err"] == "substitution"
    assert bad[i]["heard"] == "مفصلة"


def test_multiple_substitutions(p_safina):
    text = plain(p_safina).replace("ستة", "سبعة", 1).replace("خيره", "حسنه", 1)
    t, s = run(p_safina, text)
    bad = non_correct(s)
    assert len(bad) == 2 and all(b["s"] == INCORRECT for b in bad.values())


def test_one_omitted_word(p_risala):
    text = plain(p_risala).replace(" حجة ", " ")
    t, s = run(p_risala, text)
    bad = non_correct(s)
    i = idx_of(p_risala, "حجة")
    assert list(bad) == [i] and bad[i]["err"] == "omission" and bad[i]["s"] == INCORRECT


def test_multiple_omitted_words(p_safina):
    text = plain(p_safina).replace("وملائكته، ", "").replace("وكتبه ", "", 1)
    text = plain(p_safina)
    words = text.split()
    i1, i2 = idx_of(p_safina, "وملائكته"), idx_of(p_safina, "وكتبه")
    words = [w for k, w in enumerate(words) if k not in (i1, i2)]
    t, s = run(p_safina, " ".join(words))
    bad = non_correct(s)
    assert set(bad) == {i1, i2}
    assert all(b["err"] == "omission" for b in bad.values())


def test_added_words_do_not_cascade(p_safina):
    words = plain(p_safina).split()
    k = idx_of(p_safina, "وكتبه")
    words.insert(k + 1, "ورسله")
    t, s = run(p_safina, " ".join(words))
    assert all(x == CORRECT for x in states(s))
    ins = [e for e in s["events"] if e["type"] == "insertion"]
    assert len(ins) == 1 and ins[0]["heard"] == "ورسله"


def test_repeated_word(p_risala):
    words = plain(p_risala).split()
    k = idx_of(p_risala, "كتب")
    words.insert(k + 1, words[k])
    t, s = run(p_risala, " ".join(words))
    assert all(x == CORRECT for x in states(s))
    assert [e["type"] for e in s["events"]] == ["repetition"]


def test_repeated_phrase_restart(p_safina):
    words = plain(p_safina).split()
    a, b = idx_of(p_safina, "أن"), idx_of(p_safina, "وباليوم")
    hyp = words[: b + 2] + words[a : b + 2] + words[b + 2 :]
    t, s = run(p_safina, " ".join(hyp))
    assert all(x == CORRECT for x in states(s))
    assert "restart" in [e["type"] for e in s["events"]]
    assert t.results()["insertions"] == 0


def test_restarting_sentence_after_hesitation(p_risala):
    # reciter says the first half, stops, restarts the sentence from the beginning
    words = plain(p_risala).split()
    hyp = words[:6] + words
    t, s = run(p_risala, " ".join(hyp))
    assert all(x == CORRECT for x in states(s))


def test_self_correction_immediate(p_safina):
    words = plain(p_safina).split()
    k = idx_of(p_safina, "وكتبه")
    words.insert(k, "وكتابه")   # wrong form, then the right one
    t, s = run(p_safina, " ".join(words))
    assert s["words"][k]["s"] == SELF_CORRECTED
    assert t.results()["self_corrected"] == 1 and t.results()["substitutions"] == 0


def test_self_correction_by_going_back(p_safina):
    words = plain(p_safina).split()
    k = idx_of(p_safina, "وكتبه")
    wrong = words[:k] + ["وأنبيائه"] + words[k - 2 : k] + words[k:]   # error, back up 2 words, redo
    t, s = run(p_safina, " ".join(wrong))
    assert s["words"][k]["s"] == SELF_CORRECTED
    others = [w for w in s["words"] if w["i"] != k]
    assert all(w["s"] == CORRECT for w in others)


def test_single_error_does_not_mark_rest_incorrect(p_safina):
    words = plain(p_safina).split()
    k = 10
    words[k] = "كلمة"
    t, s = run(p_safina, " ".join(words))
    bad = non_correct(s)
    assert list(bad) == [k]


def test_skip_passage_and_resume_later(safina):
    p = safina.passage("p2.w1", "p6.w10")
    words = plain(p).split()
    hyp = words[:8] + words[30:]          # jump over 22 words
    t, s = run(p, " ".join(hyp))
    st = states(s)
    assert st[:8] == [CORRECT] * 8
    assert all(x == SKIPPED for x in st[8:30])
    assert all(x == CORRECT for x in st[30:])
    assert t.results()["omissions"] == 0
    assert "skip" in [e["type"] for e in s["events"]]


def test_resume_from_later_position_at_start(safina):
    p = safina.passage("p2.w1", "p6.w10")
    words = plain(p).split()
    t, s = run(p, " ".join(words[20:]))
    st = states(s)
    assert all(x == SKIPPED for x in st[:20]) and all(x == CORRECT for x in st[20:])


def test_not_yet_reached_words_stay_hidden(p_safina):
    words = plain(p_safina).split()
    t, s = run(p_safina, " ".join(words[:15]), finalize=False)
    st = states(s)
    assert all(x == CORRECT for x in st[:15])
    assert all(x == HIDDEN for x in st[15:])


def test_similar_neighbouring_passages(bayquniyya):
    # Verses 22 & 23 both start with «وما»; reciting verse 23 after 21 must not map onto 22.
    p = bayquniyya.passage("v20.w1", "v24.w9")
    ws = plain(p).split()
    v22 = [i for i, w in enumerate(p) if w.unit_id == "v22"]
    hyp = [w for i, w in enumerate(ws) if i not in v22]    # verse 22 omitted entirely
    t, s = run(p, " ".join(hyp))
    for i, w in enumerate(p):
        exp = CORRECT if w.unit_id != "v22" else (SKIPPED, INCORRECT)
        if w.unit_id == "v22":
            assert s["words"][i]["s"] in exp
        else:
            assert s["words"][i]["s"] == CORRECT, (i, w.display, s["words"][i])


def test_asr_split_and_joined_words(safina):
    p = safina.passage("p2.w1", "p2.w20")    # contains «لاإله إلاالله» written joined in source
    text = plain(p).replace("لاإله", "لا إله").replace("إلاالله", "إلا الله")
    t, s = run(p, text)
    assert all(x == CORRECT for x in states(s))
    # and the opposite: ASR joins two reference words
    text2 = plain(p).replace("رسول الله", "رسولالله")
    t, s = run(p, text2)
    assert all(x == CORRECT for x in states(s))


def test_asr_digit_for_number_word(p_safina):
    text = plain(p_safina).replace("ستة", "6", 1)
    t, s = run(p_safina, text)
    assert all(x == CORRECT for x in states(s))


# --------------------------------------------- uncertainty & stability
def test_low_confidence_mismatch_is_uncertain(p_risala):
    t = RecitationTracker(p_risala)
    hw = hyp_words_from_text(plain(p_risala))
    k = idx_of(p_risala, "حجة")
    hw[k] = HypWord(text="حجر", norm="حجر", prob=0.2)
    t.add_committed(hw)
    t.finalize()
    s = t.snapshot()
    assert s["words"][k]["s"] == UNCERTAIN and s["words"][k]["unc"] == "low_asr_confidence"
    r = t.results()
    assert r["substitutions"] == 0 and r["uncertain_words"] == 1
    assert r["accuracy"] == 1.0 and r["accuracy_range"][0] < 1.0


def test_near_miss_with_medium_confidence_is_uncertain(p_risala):
    t = RecitationTracker(p_risala)
    hw = hyp_words_from_text(plain(p_risala))
    k = idx_of(p_risala, "مختصرة")
    hw[k] = HypWord(text="مختصره", norm="مختصرا", prob=0.7)   # one letter off
    t.add_committed(hw)
    t.finalize()
    assert t.snapshot()["words"][k]["s"] == UNCERTAIN
    # strict mode reports it as an error
    t2 = RecitationTracker(p_risala, TrackerConfig(strict=True))
    t2.add_committed(hw)
    t2.finalize()
    assert t2.snapshot()["words"][k]["s"] == INCORRECT


def test_errors_are_pending_until_confirmed(p_risala):
    words = plain(p_risala).split()
    k = idx_of(p_risala, "مختصرة")
    words[k] = "مفصلة"
    t = RecitationTracker(p_risala)
    t.add_committed(hyp_words_from_text(" ".join(words[: k + 1])))
    assert t.snapshot()["words"][k]["s"] == PENDING          # just heard: no alert yet
    t.add_committed(hyp_words_from_text(" ".join(words[k + 1 : k + 2])))
    assert t.snapshot()["words"][k]["s"] == PENDING
    t.add_committed(hyp_words_from_text(" ".join(words[k + 2 : k + 3])))
    s = t.snapshot()
    assert s["words"][k]["s"] == INCORRECT and s["new_alerts"] == [k]
    assert t.snapshot()["new_alerts"] == []                    # alert fires once


def test_endpoint_confirms_errors(p_risala):
    words = plain(p_risala).split()
    k = idx_of(p_risala, "مختصرة")
    words[k] = "مفصلة"
    t = RecitationTracker(p_risala)
    t.add_committed(hyp_words_from_text(" ".join(words[: k + 1])))
    assert t.snapshot()["words"][k]["s"] == PENDING
    t.mark_endpoint()            # long pause after the error
    assert t.snapshot()["words"][k]["s"] == INCORRECT


def test_partial_updates_never_corrupt_committed_state(p_risala):
    words = plain(p_risala).split()
    t = RecitationTracker(p_risala)
    t.add_committed(hyp_words_from_text(" ".join(words[:5])))
    # the recognizer flips its partial hypothesis several times
    for wrong in ("كتاب", "كتب حجة", "كذب", "كتب حجه الاسلام"):
        t.set_partial(hyp_words_from_text(wrong, committed=False))
        s = t.snapshot()
        assert all(w["s"] in (CORRECT, PENDING, HIDDEN) for w in s["words"])   # never INCORRECT
    t.set_partial([])
    s = t.snapshot()
    assert states(s)[:5] == [CORRECT] * 5 and states(s)[5:] == [HIDDEN] * (len(words) - 5)
    t.add_committed(hyp_words_from_text(" ".join(words[5:])))
    t.finalize()
    assert all(x == CORRECT for x in states(t.snapshot()))


def test_partial_correct_words_are_provisional(p_risala):
    words = plain(p_risala).split()
    t = RecitationTracker(p_risala)
    t.add_committed(hyp_words_from_text(" ".join(words[:3])))
    t.set_partial(hyp_words_from_text(" ".join(words[3:5]), committed=False))
    s = t.snapshot()
    assert [w["p"] for w in s["words"][:5]] == [False, False, False, True, True]


def test_incremental_equals_batch(p_safina):
    text = plain(p_safina).replace("ستة", "سبعة", 1)
    words = text.split()
    t1 = RecitationTracker(p_safina)
    for w in words:
        t1.add_committed(hyp_words_from_text(w))
    t1.finalize()
    t2, _ = run(p_safina, text)
    assert states(t1.snapshot()) == states(t2.snapshot())


def test_long_pause_between_words(p_risala):
    words = plain(p_risala).split()
    t = RecitationTracker(p_risala)
    t.add_committed(hyp_words_from_text(" ".join(words[:10])))
    t.mark_endpoint()
    t.snapshot()
    t.add_committed(hyp_words_from_text(" ".join(words[10:])))
    t.finalize()
    assert all(x == CORRECT for x in states(t.snapshot()))


def test_hints_are_not_counted_as_memorized(p_risala):
    words = plain(p_risala).split()
    t = RecitationTracker(p_risala)
    t.add_committed(hyp_words_from_text(" ".join(words[:4])))
    t.snapshot()
    h = t.hint()
    assert h == 4
    t.add_committed(hyp_words_from_text(" ".join(words[4:])))
    t.finalize()
    s = t.snapshot()
    assert s["words"][4]["s"] == HINTED
    r = t.results()
    assert r["hints_used"] == 1 and r["correct"] == len(words) - 1


def test_reveal_all(p_risala):
    t = RecitationTracker(p_risala)
    t.add_committed(hyp_words_from_text("وبعد فهذه"))
    t.reveal_all()
    s = t.snapshot()
    assert states(s)[:2] == [CORRECT, CORRECT] and set(states(s)[2:]) == {HINTED}


def test_unrelated_speech_is_insertions_not_errors(p_risala):
    t, s = run(p_risala, "السلام عليكم ورحمة الله", finalize=False)
    assert sum(1 for w in s["words"] if w["s"] == INCORRECT) == 0


def test_fixed_lag_window_long_session(safina):
    from mateen_core.align import AlignConfig
    p = safina.passage("p1.w1", "p40.w5")
    t = RecitationTracker(p, align_config=AlignConfig(max_columns=60))
    words = plain(p).split()
    for k in range(0, len(words), 7):
        t.add_committed(hyp_words_from_text(" ".join(words[k:k + 7])))
    t.finalize()
    st = states(t.snapshot())
    assert st.count(CORRECT) >= len(words) - 2


def test_regression_soft_filler_that_is_a_real_word(safina):
    # «أم» normalizes to "ام", which is also a hesitation sound. It must not be dropped
    # when the passage contains it (bug found by tools/eval_alignment.py).
    p = [w for w in safina.words if w.norm == "ام"]
    assert p, "fixture expects «أم» in the Safina"
    i = p[0].index
    passage = safina.words[i - 5 : i + 5]
    t, s = run(passage, plain(passage))
    assert all(x == CORRECT for x in states(s))


def test_filler_dropped_when_not_in_passage(p_risala):
    words = plain(p_risala).split()
    words.insert(3, "اممم")
    words.insert(6, "ام")      # «ام» is not a word of this passage -> treated as hesitation
    t, s = run(p_risala, " ".join(words))
    assert all(x == CORRECT for x in states(s))
    assert t.results()["insertions"] == 0
