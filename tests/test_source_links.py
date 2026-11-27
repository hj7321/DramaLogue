"""Source discovery is deliberately independent of content permission."""

from backend.domain.search import search
from backend.models import SearchRequest


def test_curated_source_links_do_not_become_verified_dialogue():
    work = {
        "id": "wd:Q123", "title": "Fictional catalogue record", "is_demo": False,
        "original_language": "en", "source_id": "wikidata",
        "source_url": "https://www.wikidata.org/wiki/Q123",
        "source_links": [{"source_id": "index", "title": "Transcript index",
                          "url": "https://example.org/index", "note": "Index only; permission pending"}],
    }
    request = SearchRequest(mode="real", language="en", work_ids=[work["id"]],
                            term={"id": "1", "word": "light", "meaning": "빛", "confirmed": True})
    result = search(request, get_work=lambda *_: work,
                    sources=[{"id": "index", "rights": {"retain_url": True}},
                             {"id": "wikidata", "rights": {"retain_url": False}}])
    assert result.status == "blocked"
    assert not result.selected_examples and not result.supplement_examples
    assert not result.searched_work_ids
    assert result.links[0].url == "https://example.org/index"
    assert result.links[0].retain_url
    assert not result.links[1].retain_url
