"""Synthetic Conversation pages. Never store or replay the original lessons."""

import re

import pytest

from backend.adapters import voa_page
from backend.adapters.providers import ProviderUnavailable


def page(content, episode=1, level=1):
    url = voa_page.SERIES[level][episode]["url"]
    return (f'<link rel="canonical" href="{url}"><h1>Lesson {episode}: Test</h1>'
            '<p>A: Intro.</p><h2>Conversation:</h2>' + content
            + '<h3>Practice</h3><p>B: Quiz answer.</p>')


def test_dialogue_keeps_original_row_numbers_and_exact_spoken_fragments():
    rows = [
        "A: (whispers) Please hurry! [gets up] Look outside. (laughs) Now!",
        "MUSIC: Placeholder.",
        "B: (looks at the window)",
        "Note: Editorial comment.",
        "A: Ready? (sings) Placeholder.",
        "B: (singing) Placeholder.",
        "B: Yes, I'm ready.",
    ]
    parser = voa_page.parse_page(page(
        '<div class="player">Player: Intro.</div>'
        '<p>Complete the exercise.</p>'
        '<div>' + '<br>'.join(rows).replace('hurry', '<em>hurry</em>') + '</div>'
        '<p>More exercises.</p>'
    ), 1)
    assert parser.rows == rows
    assert list(parser.dialogue.items()) == [
        (1, "Please hurry!"), (2001, "Look outside."), (2002, "Now!"),
        (5, "Ready?"), (7, "Yes, I'm ready."),
    ]


def test_parenthetical_clarifications_and_quoted_turns_are_searchable():
    clarification = "<p>Guide: Look!</p><p>Guide: There are several (many) examples.</p>"
    parser = voa_page.parse_page(page(clarification, 2, 2), 2, 2)
    assert parser.dialogue[2] == "There are several (many) examples."

    quote = "<p>Guide: Remember? (Anna: Check the weather.) Exactly.</p>"
    parser = voa_page.parse_page(page(quote, 13, 2), 13, 2)
    assert list(parser.dialogue.values()) == ["Remember?", "Check the weather.", "Exactly."]


def test_pinned_continuation_only_appears_in_its_original_lesson_and_position(monkeypatch):
    continuation = "A/B: Right here!"
    monkeypatch.setitem(voa_page.CONTINUATIONS, "1.1", [
        [2, 1, len("A/B:"), voa_page.digest(continuation)],
    ])
    content = "<p>A: Where?</p><p>(points)</p><p>A/B: Right <b>here!</b></p><p>B: Thanks.</p>"
    parser = voa_page.parse_page(page(content), 1)
    assert parser.rows == ["A: Where?", "B: Thanks."]
    assert list(parser.dialogue.items()) == [(1, "Where?"), (1001, "Right here!"), (2, "Thanks.")]
    other = voa_page.parse_page(page(content, level=2), 1, 2)
    assert other.dialogue == {1: "Where?", 2: "Thanks."}


@pytest.mark.parametrize("content", [
    "<p>A: First.</p><p>Edited.</p><p>B: Last.</p>",
    "<p>A: First.</p><p>B: Last.</p>",
    "<p>A: First.</p><p>B: Last.</p><p>Middle.</p>",
    "<p>A: First.</p><p>Inserted.</p><p>Middle.</p><p>B: Last.</p>",
])
def test_edited_missing_or_moved_continuation_fails_closed(monkeypatch, content):
    monkeypatch.setitem(voa_page.CONTINUATIONS, "1.1", [[1, 1, 0, voa_page.digest("Middle.")]])
    with pytest.raises(ProviderUnavailable):
        voa_page.parse_page(page(content), 1)


def test_continuation_inventory_contains_only_indices_and_fingerprints():
    for lesson, records in voa_page.CONTINUATIONS.items():
        level, episode = map(int, lesson.split("."))
        assert episode in voa_page.SERIES[level]
        assert [row[0] for row in records] == sorted({row[0] for row in records})
        for ordinal, previous, prefix, fingerprint in records:
            assert ordinal > 0 and previous > 0 and prefix >= 0
            assert re.fullmatch(r"[0-9a-f]{64}", fingerprint)
