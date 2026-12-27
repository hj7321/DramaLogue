"""Synthetic dialogue only. All highlighted text must come from the source."""

import pytest

from backend.domain import voa_match
from backend.domain.analyzers import Match
from backend.domain.voa_match import excerpt, find_match


@pytest.mark.parametrize("text,query,expected", [
    ("A CAR! A carpet, a car.", "car", ["CAR", "car"]),
    ("Let’s go, let's go!", "LET'S GO!", ["Let’s go", "let's go"]),
    ("Meet O'Neill.", "O’Neill", ["O'Neill"]),
    ("A well‑known name. Well  known.", "well-known", ["well‑known", "Well  known"]),
    ("Say ‘hello’ to my co-worker.", "worker", ["worker"]),
    ("We met, then meet again.", "meet", ["meet"]),
    ("A ﬂower, a flower.", "flower", ["ﬂower", "flower"]),
])
def test_exact_matches_keep_source_spelling_and_offsets(text, query, expected, monkeypatch):
    def unexpected_load():
        pytest.fail("Exact matches should not require a morphology model")

    monkeypatch.setattr(voa_match, "_english_lemma", unexpected_load)
    match = find_match(text, query)
    assert match and match.match_type == "exact"
    segments = match.segments(text)
    assert "".join(part["text"] for part in segments) == text
    assert [part["text"] for part in segments if part["match"]] == expected


@pytest.mark.parametrize("text,query,highlight", [
    ("They bought a book.", "buy", "bought"),
    ("The mice hid.", "mouse", "mice"),
    ("We took\tcare of everyone.", "take care of", "took\tcare of"),
    ("He’s looking forward to it.", "look forward to", "looking forward to"),
    ("Go home.", "went home", "Go home"),
    ("She’s about to start.", "be about to", "She’s about to"),
    ("The children’s books arrived.", "child", "children’s"),
])
def test_inflected_words_and_phrases(text, query, highlight):
    match = find_match(text, query)
    assert match and match.match_type == "inflected"
    assert [text[a:b] for a, b in match.spans] == [highlight]


@pytest.mark.parametrize("text,query,highlight", [
    ("O’Neill’s keys.", "O'Neill", "O’Neill’s"),
    ("Don’t worry.", "do not worry", "Don’t worry"),
    ("We will not leave.", "we won't leave", "We will not leave"),
    ("I'll call.", "I will call", "I'll call"),
    ("We've met.", "we’ve met", "We've met"),
    ("Visit the café.", "café", "café"),
])
def test_no_model_needed_for_spelling_and_contractions(text, query, highlight, monkeypatch):
    monkeypatch.setattr(voa_match, "_english_lemma", lambda: None)
    match = find_match(text, query)
    assert match and [text[a:b] for a, b in match.spans] == [highlight]


@pytest.mark.parametrize("text,query", [
    ("A carpet, scar, car2 and my_car.", "car"),
    ("They will arrive.", "come"),
    ("Turn it off.", "turn off"),
    ("We look. Up there!", "look up"),
    ("Go, home is far away.", "go home"),
    ("Can't you see?", "can"),
    ("It’s yours.", "it"),
    ("Neil and O’Neill.", "Neill"),
    ("They are ready.", ".*"),
    ("A word.", "word.*"),
    ("A word.", " "),
    ("", "word"),
])
def test_no_substrings_synonyms_gaps_or_query_regex(text, query):
    assert find_match(text, query) is None


def test_excerpt_keeps_only_complete_occurrences_and_rebases_offsets():
    text = "Surrounded by people, she ran and ran until sunset, then ran again."
    match = find_match(text, "run")
    quote, local = excerpt(text, match, 26)
    assert quote in text and len(quote) <= 26
    assert quote == "people, she ran and ran"
    assert local == Match(((12, 15), (20, 23)), match.match_type, match.analyzer)
    assert "".join(part["text"] for part in local.segments(quote)) == quote


@pytest.mark.parametrize("text", ["Call me later.", "Please call me.", "Please call me later."])
def test_excerpt_respects_tight_limits_at_both_edges(text):
    match = find_match(text, "call me")
    assert excerpt(text, match, len(text)) == (text, match)
    assert excerpt(text, match, 6) is None
    quote, local = excerpt(text, match, 7)
    assert quote in text and quote.lower() == "call me"
    assert local.spans == ((0, 7),)


def test_excerpt_can_use_a_later_occurrence_when_the_first_is_too_long():
    text = "Call     me, call me!"
    quote, local = excerpt(text, find_match(text, "call me"), 7)
    assert quote == "call me" and local.spans == ((0, 7),)
