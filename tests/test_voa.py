"""Offline source boundaries and opt-in live checks for both VOA series."""

from dataclasses import replace
from hashlib import sha256
import os
import re

from fastapi.testclient import TestClient
import httpx
import pytest

from backend import catalog
from backend.adapters import sita, voa
from backend.adapters.dictionaries import LocalDictionaryProvider
from backend.adapters.providers import ProviderUnavailable
from backend.main import app

CLIENT = TestClient(app)
BASE = {"mode": "real", "language": "en", "work_ids": [voa.WORK_ID]}


def lookup(word, meaning, **opts):
    term = {"word": word, "meaning": meaning, "confirmed": True, "id": "test"}
    response = CLIENT.post("/api/search", json={**BASE, "term": term, **opts})
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    return response.json()


def stub_dialogue(monkeypatch, source, dialogue):
    def lookup_lines(word, item, limit):
        return voa.match_dialogue(dialogue, source.cues, word, item, limit), "2026-12-27T01:00:00Z"

    monkeypatch.setattr(source.transcript, "lookup", lookup_lines)


@pytest.fixture
def lesson(monkeypatch):
    # Synthetic data only. The real lesson is never written to the test suite.
    rows = [f"Pete: Test turn {n}." for n in range(1, 10)]
    rows[2] = "Pete: I picked up a bright yellow umbrella."
    rows[3] = "Anna: We could meet at the cafe."
    rows[4] = "Anna: Or meet after class."
    rows[8] = "Anna: A new map."
    html = (f'<link href="{voa.URL}" rel="canonical"><h1>Lesson 1: Welcome!</h1>'
            '<div>Anna: Not dialogue.</div><h2>Conversation</h2>'
            '<script>document.write("<div>Pete: Test</div>")</script>'
            + "".join(f"<div>{row}</div>" for row in rows)
            + "<h2>Activity</h2><div>Anna: We meet outside the section.</div>")
    robots = "User-agent: *\nDisallow: /private/"
    monkeypatch.setattr(voa, "RULES_DIGEST", sha256(robots.encode()).hexdigest())
    monkeypatch.setattr(voa, "CONVERSATION_DIGEST", sha256("\n".join(rows).encode()).hexdigest())
    monkeypatch.setattr(voa, "CUES", tuple(
        replace(cue, digest=sha256(rows[int(cue.frame[-2:]) - 1].encode()).hexdigest()) for cue in voa.CUES
    ))
    monkeypatch.setattr(voa, "transcript", voa.OfficialLesson())
    monkeypatch.setattr(voa.time, "sleep", lambda _: None)
    calls = []

    def fetch(url):
        calls.append(url)
        return {voa.ROBOTS: robots, voa.URL: html}[url]

    monkeypatch.setattr(voa, "_fetch", fetch)
    return calls, html


def test_lesson_scope_meanings_and_no_early_fetch(lesson):
    calls, _ = lesson
    for q in ("VOA", "렛츠 런 잉글리시", "Let’s Learn English", "Welcome!"):
        works = catalog.list_catalog("real", q=q, country="US", media_type="educational_series",
                                     text_language="en", status="original_verified")["items"]
        assert {w["id"] for w in works} == ({voa.WORK_ID} if q == "Welcome!" else set(voa.LEVELS))
        work = next(w for w in works if w["id"] == voa.WORK_ID)
        assert work["declared_episode_count"] == 52 and work["verified_episode_count"] == 52
        asset = work["assets"][0]
        assert [a["episode"] for a in work["assets"]] == list(range(1, 53))
        assert asset["episode"] == 1 and asset["source_url"] == voa.URL
    assert not voa.source().asset_for({**work, "assets": [{**asset, "episode": 2}]})
    assert not voa.source().asset_for({**work, "assets": [{**asset, "source_url": voa.ORIGIN}]})
    assert CLIENT.get("/api/sources").json()["providers"]["voa_scope"] == voa.scope_counts()
    assert voa.source().scope_counts() == {"lines": 6, "words": 12, "idioms": 3}
    for ids in ([], [sita.WORK_ID], [voa.WORK_ID]):
        result = CLIENT.post("/api/meanings", json={**BASE, "work_ids": ids, "words": ["nice to meet you"]})
        candidate = result.json()["items"][0]["candidates"][0]
        if ids == [voa.WORK_ID]:
            assert candidate["definition"] == "만나서 반가워요" and candidate["source_url"] == voa.URL
        else:
            assert candidate["lookup_type"] != "reviewed"
    assert not calls


@pytest.mark.parametrize("episode", [0, 53, "2", False, None, -1, 2.5])
def test_invalid_episode_is_rejected_before_access(lesson, episode):
    calls, _ = lesson
    term = {"id": "a", "word": "meet", "meaning": "만나다", "confirmed": True}
    for endpoint, data in [("meanings", {"words": ["meet"]}), ("recommendations", {}), ("search", {"term": term})]:
        result = CLIENT.post(f"/api/{endpoint}", json={**BASE, **data, "voa_episode": episode})
        assert result.status_code == 422
    assert not calls


@pytest.mark.parametrize("work_id,count", [(voa.WORK_ID, 52), (voa.LEVEL2_WORK_ID, 30)])
def test_all_episode_bindings_are_complete_and_distinct(work_id, count):
    work = catalog.get_work(work_id, "real")
    assert work["declared_episode_count"] == work["verified_episode_count"] == count
    assert len({a["source_url"] for a in work["assets"]}) == count
    other_id = next(key for key in voa.LEVELS if key != work_id)
    other = catalog.get_work(other_id, "real")
    ids = set()
    for episode in range(1, count + 1):
        source = voa.source(episode, work_id=work_id)
        assert source.asset_for(other) is None
        asset = source.asset_for(work)
        assert asset["episode"] == episode
        assert source.episode_title.casefold() == source.link_title.split(": ", 1)[1].casefold()
        assert source.expression_for(asset["sample_word"]).meanings[0] == asset["sample_meaning"]
        frames = {cue.frame for cue in source.cues}
        assert len(frames) == len(source.cues) and all(cue.translation and cue.context for cue in source.cues)
        assert frames == {frame for item in source.expressions for frame in item.frames}
        assert {source.example_id(frame) for frame in frames}.isdisjoint(ids)
        ids.update(source.example_id(frame) for frame in frames)
        assert all(1 <= len(set(item.frames)) == len(item.frames) <= 5 for item in source.expressions)
        assert all(item.level in ("low", "medium", "high") for item in source.expressions)


def test_level2_catalog_reviewed_senses_and_no_cross_level_fetch(lesson, monkeypatch):
    calls, html = lesson
    work_id = voa.LEVEL2_WORK_ID
    for query in ("VOA Level 2", "VOA 레벨 2", "Dream a Little Dream", "Budget Cuts"):
        work, = catalog.list_catalog("real", q=query, media_type="educational_series")["items"]
        assert work["id"] == work_id
    assert CLIENT.get("/api/sources").json()["providers"]["voa_level2_scope"] == voa.scope_counts(2)
    assert voa.source().transcript is not voa.source(1, work_id=work_id).transcript
    with pytest.raises(ProviderUnavailable):
        voa.verify_cues(html, 1, 2)
    last = voa.source(30, work_id=work_id)
    opts = {"work_ids": [work_id, voa.WORK_ID], "voa_level2_episode": 30}
    rows = CLIENT.post("/api/meanings", json={**BASE, **opts, "words": ["hurry", "nice to meet you"]}).json()["items"]
    assert rows[0]["candidates"][0]["source_url"] == last.url
    assert rows[1]["candidates"][0]["source_url"] == voa.URL
    assert not calls
    stub_dialogue(monkeypatch, voa.source(1, work_id=work_id), {"l1-01": "An unrelated line."})
    assert lookup("hurry", "서두름", work_ids=[work_id])["status"] == "no_results"
    frame = last.expression_for("hurry").frames[0]
    stub_dialogue(monkeypatch, last, {frame: "I am in a hurry."})
    result = lookup("hurry", "서두름", **opts)
    example, = result["selected_examples"]
    assert result["searched_work_ids"] == opts["work_ids"]
    assert example["work_id"] == work_id and example["episode"] == 30 and example["source_url"] == last.url
    assert not example["rights"]["persist_text"] and not example["rights"]["export_text"]
    assert calls == [voa.ROBOTS, voa.URL]


@pytest.mark.parametrize("episode", [0, 31, 52, "1", True, None, 1.5])
def test_invalid_level2_episode_is_rejected_before_access(lesson, episode):
    calls, _ = lesson
    data = {**BASE, "work_ids": [voa.LEVEL2_WORK_ID], "voa_level2_episode": episode}
    term = {"word": "hurry", "meaning": "서두름", "confirmed": True, "id": "test"}
    for path, args in (("meanings", {"words": ["hurry"]}), ("recommendations", {}), ("search", {"term": term})):
        assert CLIENT.post(f"/api/{path}", json={**data, **args}).status_code == 422
    assert not calls


def test_lesson_specific_meanings_links_and_isolation(lesson, monkeypatch):
    calls, _ = lesson
    last = voa.source(52)
    data = {**BASE, "voa_episode": 52, "words": ["share", "meet"]}
    rows = CLIENT.post("/api/meanings", json=data).json()["items"]
    assert rows[0]["candidates"][0]["source_url"] == last.url
    assert rows[0]["candidates"][0]["definition"] == "전하다"
    assert not any(c["source_url"] == voa.URL for row in rows for c in row["candidates"])
    stub_dialogue(monkeypatch, last, {"l52-01": "An unrelated line."})
    assert lookup("meet", "만나다", voa_episode=52)["status"] == "no_results"
    assert not calls

    def unavailable(*args):
        raise ProviderUnavailable("unavailable")

    monkeypatch.setattr(last.transcript, "lookup", unavailable)
    result = lookup("share", "전하다", voa_episode=52)
    assert result["status"] == "error" and not result["selected_examples"]
    assert [link["url"] for link in result["links"]] == [last.url]
    assert not calls


def test_mobile_contraction_keeps_the_original_highlight(monkeypatch):
    stub_dialogue(monkeypatch, voa.source(), {"l1-05": "After lunch, let's try that again!"})
    result = lookup("Let’s try that again", "다시 해 봐요")
    example, = result["selected_examples"]
    assert example["match_type"] == "exact"
    assert [s["text"] for s in example["segments"] if s["match"]] == ["let's try that again"]


def test_sense_restrictions_and_private_cache(lesson):
    calls, _ = lesson
    assert lookup("unlisted", "기타")["status"] == "no_results"
    assert calls == [voa.ROBOTS, voa.URL]
    result = lookup("meet", "만나다")
    assert result["status"] == "complete" and result["searched_work_ids"] == [voa.WORK_ID]
    assert len(result["selected_examples"]) == 2
    for ex in result["selected_examples"]:
        assert ex["episode"] == 1 and ex["episode_title"] == "Welcome!" and ex["season"] is None
        assert ex["kind"] == "transcript" and ex["verification"] == "source_verified"
        assert ex["source_url"] == voa.URL and ex["source_id"] == voa.SOURCE_ID
        assert not ex["rights"]["persist_text"] and not ex["rights"]["export_text"]
        assert ex["rights"]["retain_url"] and [s["text"] for s in ex["segments"] if s["match"]] == ["meet"]
        assert ex["sense_verified"] and ex["meaning"] == "만나다"
    assert lookup("meet", "마주치다")["selected_examples"][0]["meaning"] == "마주치다"
    assert calls == [voa.ROBOTS, voa.URL, voa.URL]
    different = lookup("meet", "요구를 충족하다")["selected_examples"]
    assert different and all(not ex["sense_verified"] and not ex["meaning"] for ex in different)
    assert lookup("well", "우물")["selected_examples"] == []


def test_unlisted_word_and_phrase_in_unannotated_turn(lesson):
    calls, _ = lesson
    term = {"id": "u", "word": "umbrella", "meaning": "우산", "confirmed": False}
    assert CLIENT.post("/api/search", json={**BASE, "term": term}).status_code == 422
    assert not calls
    for word, meaning, highlight in [("UMBRELLA", "우산", "umbrella"), ("pick up", "집어 들다", "picked up")]:
        result = lookup(word, meaning)
        assert result["status"] == "complete" and result["meaning"] == meaning
        example, = result["selected_examples"]
        assert example["verification"] == "source_verified" and not example["sense_verified"]
        assert not example["meaning"] and not example["explanation"] and example["context"] is None
        assert [s["text"] for s in example["segments"] if s["match"]] == [highlight]
        assert not example["rights"]["persist_text"] and not example["rights"]["export_text"]
        assert example["source_url"] == voa.URL
    assert lookup("outside", "밖")["status"] == "no_results"
    assert lookup("Pete", "이름")["status"] == "no_results"  # Speaker label only.
    assert len(lookup("turn", "순서")["selected_examples"]) == 5


def test_new_word_in_an_annotated_line_keeps_only_evidenced_translation(lesson, monkeypatch):
    example, = lookup("cafe", "카페")["selected_examples"]
    assert not example["sense_verified"] and not example["meaning"]
    assert example["explanation"] and example["context"]
    monkeypatch.setenv("DRAMALOGUE_EXCERPT_MAX_CHARS", "9")
    clipped, = lookup("cafe", "카페")["selected_examples"]
    assert "cafe" in clipped["quote"] and len(clipped["quote"]) <= 9
    assert not clipped["explanation"] and not clipped["context"]


def test_full_dialogue_cache_expires_without_retaining_unmatched_rows(lesson, monkeypatch):
    calls, _ = lesson
    first = lookup("umbrella", "우산")
    assert first["selected_examples"] and lookup("umbrella", "다른 뜻")["selected_examples"] == first["selected_examples"]
    reader = voa.transcript
    assert "umbrella" not in repr(reader._verified) and "Test turn 7" not in repr(reader._last_search)
    assert calls == [voa.ROBOTS, voa.URL]
    monkeypatch.setattr(reader, "_valid_until", 0)
    monkeypatch.setattr(voa, "_fetch", lambda url: "<html>Maintenance</html>")
    expired = lookup("umbrella", "우산")
    assert expired["status"] == "error" and not expired["selected_examples"] and reader._last_search is None


def test_cross_level_reviewed_senses_outrank_five_text_hits(monkeypatch):
    first = voa.source(1, work_id=voa.LEVEL2_WORK_ID)
    second = voa.source(1)
    stub_dialogue(monkeypatch, first, {f"l1-{n}": f"We meet on day {n}." for n in range(20, 26)})
    stub_dialogue(monkeypatch, second, {"l1-03": "Meet us!", "l1-04": "We could meet at the cafe."})
    examples = lookup("meet", "만나다", work_ids=[first.work_id, second.work_id])["selected_examples"]
    assert len(examples) == 5
    assert examples[0]["sense_verified"] and examples[0]["work_id"] == second.work_id
    assert all(not hit["sense_verified"] and hit["work_id"] == first.work_id for hit in examples[1:])


def test_dialogue_dedup_prefers_the_reviewed_turn():
    source = voa.source()
    lines = {"l1-03": "Meet us.", "l1-04": "Meet us.", "l1-07": "We meet here."}
    hits = voa.match_dialogue(lines, source.cues, "meet", source.expression_for("meet"), 240)
    assert [(hit.frame, hit.sense_verified) for hit in hits] == [("l1-04", True), ("l1-07", False)]


@pytest.mark.parametrize("original,changed", [
    (voa.URL, voa.ORIGIN), ("Lesson 1:", "Lesson 2:"), ("Conversation", "Review"),
    ("meet at", "stand at"), ("Anna: Or", "Pete: Or"), ("Test turn 7", "Changed context"),
    ("<h2>Activity", "<div>Anna: Added</div><h2>Activity"),
])
def test_reject_wrong_lesson_or_changed_conversation(lesson, original, changed):
    _, html = lesson
    with pytest.raises(ProviderUnavailable):
        voa.verify_cues(html.replace(original, changed))


def test_changed_robots_stops_before_lesson(lesson, monkeypatch):
    calls = []

    def disallow(url):
        calls.append(url)
        return "User-agent: *\nDisallow: /"

    monkeypatch.setattr(voa, "_fetch", disallow)
    result = lookup("meet", "만나다")
    assert calls == [voa.ROBOTS] and result["status"] == "error"
    assert result["links"][0]["url"] == voa.URL and not result["supplement_examples"]


def test_revoked_access_blocks_search_and_recommendations(lesson, monkeypatch):
    calls, _ = lesson
    work = catalog.get_work(voa.WORK_ID, "real")
    work["assets"][0]["rights"]["auto_access"] = False
    monkeypatch.setattr(catalog, "get_work", lambda *_: work)
    assert lookup("meet", "만나다")["status"] == "blocked"
    assert CLIENT.post("/api/recommendations", json=BASE).json()["status"] == "blocked"
    assert not calls


@pytest.mark.parametrize("status", [301, 403, 429, 500, "timeout"])
def test_remote_failures_do_not_follow_or_reclassify(monkeypatch, status):
    from contextlib import contextmanager

    @contextmanager
    def stream(method, url, **options):
        assert method == "GET" and url == voa.URL and not options["follow_redirects"]
        if status == "timeout":
            raise httpx.ReadTimeout("timeout")
        yield httpx.Response(status, headers={"Location": "https://example.org/"})

    monkeypatch.setattr(httpx, "stream", stream)
    with pytest.raises(ProviderUnavailable):
        voa._fetch(voa.URL)
    with pytest.raises(ProviderUnavailable):
        voa._fetch("https://example.org/")


def test_no_stale_data_on_failed_refresh(lesson, monkeypatch):
    calls, _ = lesson
    reader = voa.transcript
    reader.read()
    reader.read()
    assert calls == [voa.ROBOTS, voa.URL]
    monkeypatch.setattr(reader, "_valid_until", 0)
    monkeypatch.setattr(reader, "_next_try", 0)
    monkeypatch.setattr(voa, "_fetch", lambda url: "<html>Maintenance</html>")
    with pytest.raises(ProviderUnavailable):
        reader.read()
    assert reader._verified is None


def test_combined_evidence_and_failure_isolation(lesson, monkeypatch):
    monkeypatch.setattr(sita, "configured", lambda: True)
    new = next(item for item in sita.EXPRESSIONS if item.word == "new")
    monkeypatch.setattr(sita, "EXPRESSIONS", (new,))
    monkeypatch.setattr(sita.transcript, "read", lambda: ({new.frames[0]: "A new map."}, "2026-12-26T12:00:00Z"))
    ids = [sita.WORK_ID, voa.WORK_ID]
    result = lookup("new", "새로운", work_ids=ids)
    assert [ex["work_id"] for ex in result["selected_examples"]] == ids
    data = CLIENT.post("/api/recommendations", json={**BASE, "work_ids": ids}).json()
    shared, = [item for item in data["items"] if item["word"] == "new"]
    assert [proof["work_id"] for proof in shared["evidence"]] == ids

    def unavailable():
        raise ProviderUnavailable("unavailable")

    monkeypatch.setattr(sita.transcript, "read", unavailable)
    result = lookup("new", "새로운", work_ids=ids)
    assert result["status"] == "partial" and result["searched_work_ids"] == [voa.WORK_ID]
    data = CLIENT.post("/api/recommendations", json={**BASE, "work_ids": ids}).json()
    assert data["status"] == "ready" and data["coverage"]["work_ids"] == [voa.WORK_ID]
    assert data["issues"] and not result["supplement_examples"]


@pytest.mark.skipif(os.getenv("VOA_LIVE_TEST") != "1", reason="opt-in VOA Learning English check")
def test_live_lesson_all_reviewed_expressions(monkeypatch):
    # Verify many terms against the same live response, without repeated requests.
    page = voa.transcript.gate.fetch(voa.URL)
    monkeypatch.setattr(voa.transcript.gate, "fetch", lambda url: {voa.URL: page}[url])
    dictionary = LocalDictionaryProvider("en")
    for level, count in (("low", 13), ("medium", 2), ("high", 0)):
        data = CLIENT.post("/api/recommendations", json={**BASE, "difficulty": level}).json()
        assert len(data["items"]) == count
        for item in data["items"]:
            word = item["word"]
            approved = next(expr for expr in voa.EXPRESSIONS if expr.word == word)
            assert set(approved.dictionary_ids) <= {c["id"] for c in dictionary.lookup(word)["candidates"]}
            choices = CLIENT.post("/api/meanings", json={**BASE, "words": [word]}).json()["items"]
            first = choices[0]["candidates"][0]
            assert first["id"] == item["dictionary_candidate_id"], word
            for meaning in {first["definition"], item["meaning"]}:
                examples = [ex for ex in lookup(word, meaning)["selected_examples"] if ex["sense_verified"]]
                assert {ex["id"] for ex in examples} == {voa.source().example_id(f) for f in approved.frames}, word
                assert all(ex["source_url"] == voa.URL and ex["context"] and ex["explanation"] for ex in examples)


@pytest.mark.skipif(os.getenv("VOA_SERIES_LIVE_TEST") != "1", reason="explicit check of all 82 lesson pages")
@pytest.mark.parametrize("work_id,episode", [
    (work_id, episode) for work_id, level in voa.LEVELS.items() for episode in voa.SERIES[level]
])
def test_live_episode(work_id, episode, monkeypatch):
    from backend.adapters.reviewed import match_expression

    source = voa.source(episode, work_id=work_id)
    page = source.transcript.gate.fetch(source.url)
    monkeypatch.setattr(source.transcript.gate, "fetch", lambda url: {source.url: page}[url])
    lines, dialogue = voa.verify_conversation(page, episode, voa.LEVELS[work_id])
    print(f"level={voa.LEVELS[work_id]} episode={episode} turns={len(dialogue)}")
    assert all(dialogue.get(frame) == text for frame, text in lines.items()), (work_id, episode)
    errors = []
    for item in source.expressions:
        if source.expression_for(item.word) != item:
            errors.append((item.word, "incorrect mapping"))
        for frame in item.frames:
            if not match_expression(item, lines[frame], item.word) or len(lines[frame]) > 240:
                errors.append((item.word, frame))
    assert not errors, (episode, errors)
    field = "voa_episode" if work_id == voa.WORK_ID else "voa_level2_episode"
    opts = {"work_ids": [work_id], field: episode}
    data = {**BASE, **opts}
    response = CLIENT.post("/api/recommendations", json=data)
    assert response.status_code == 200
    items = response.json()["items"]
    assert {x["word"] for x in items} == {e.word for e in source.expressions if e.level == "low"}
    assert all(proof["source_url"] == source.url for x in items for proof in x["evidence"])
    sample = items[0]
    choice = CLIENT.post("/api/meanings", json={**data, "words": [sample["word"]]}).json()["items"][0]["candidates"][0]
    assert choice["id"] == sample["dictionary_candidate_id"]
    result = lookup(sample["word"], choice["definition"], **opts)
    assert result["status"] == "complete" and result["selected_examples"]
    assert result["selected_examples"][0]["sense_verified"]
    for ex in result["selected_examples"]:
        assert ex["episode"] == episode and ex["episode_title"] == source.episode_title
        assert ex["source_url"] == source.url and any(seg["match"] for seg in ex["segments"])
        if ex["sense_verified"]:
            assert ex["context"] and ex["explanation"] and ex["quote"] in lines.values()
    # Pick actual words and phrases from the page, without splitting "I'm" into "m".
    word = r"[A-Za-z]+(?:['’‘][A-Za-z]+)*"
    for pattern in (word, f"{word} {word}"):
        probe = next(
            value for frame in sorted(dialogue, key=lambda f: f in lines)
            for value in re.findall(rf"(?<![\w'’‘]){pattern}(?![\w'’‘])", dialogue[frame])
            if source.expression_for(value) is None
        )
        hits = lookup(probe, "직접 입력한 뜻", **opts)["selected_examples"]
        assert 1 <= len(hits) <= 5 and not any(hit["sense_verified"] for hit in hits)
        assert any(probe.lower() in hit["quote"].lower() for hit in hits)
        assert all(hit["source_url"] == source.url and len(hit["quote"]) <= 240 for hit in hits)
        assert all(any(hit["quote"] in line for line in dialogue.values()) for hit in hits)
