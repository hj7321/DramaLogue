"""Artwork uses explicit file-level rights and never fetches a guessed poster."""
from copy import deepcopy
from io import BytesIO
import json

import pytest

from backend.adapters import artwork
from backend.adapters.artwork import (
    COMMONS_API,
    WIKIDATA_API,
    api_json,
    artwork_from_page,
    image_candidates,
    plain_text,
    resolve_artwork,
)


def page():
    return {
        "ns": 6, "title": "File:Example photo.jpg", "imageinfo": [{
            "url": "https://upload.wikimedia.org/wikipedia/commons/a/ab/Example_photo.jpg",
            "thumburl": "https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/Example_photo.jpg/640px-Example_photo.jpg",
            "descriptionurl": "https://commons.wikimedia.org/wiki/File:Example_photo.jpg",
            "mime": "image/jpeg", "thumbmime": "image/jpeg",
            "extmetadata": {
                "LicenseShortName": {"value": "CC BY-SA 4.0"},
                "LicenseUrl": {"value": "https://creativecommons.org/licenses/by-sa/4.0/"},
                "Artist": {"value": '<a href="https://example.org">Actual author</a>'},
                "Credit": {"value": "Own work"},
                "Copyrighted": {"value": "True"},
                "ImageDescription": {"value": "Film still from the fictional test movie. Synthetic metadata fixture."},
            },
        }],
    }


def test_free_still_has_author_license_original_source_and_work_evidence():
    image = artwork_from_page(page(), "wd:Q123")
    assert image["attribution"] == "Actual author"
    assert image["license_name"] == "CC BY-SA 4.0"
    assert image["kind"] == "representative_image"
    assert image["role"] == "still"
    assert image["role_evidence"].startswith("Film still")
    assert image["evidence_url"] == "https://www.wikidata.org/wiki/Q123"
    assert image["checked_at"]
    assert "<a" not in image["attribution"]


@pytest.mark.parametrize("name,url", [
    ("Fair use", "https://creativecommons.org/licenses/by-sa/4.0/"),
    ("CC BY-NC 4.0", "https://creativecommons.org/licenses/by-nc/4.0/"),
    ("CC BY-SA 4.0", "https://evil.example/licenses/by-sa/4.0/"),
    ("CC BY-SA 4.0", "https://creativecommons.org.evil.example/licenses/by-sa/4.0/"),
    ("CC BY-SA 4.0", "https://creativecommons.org/licenses/by/4.0/"),
    ("Public domain", ""),
    ("Public domain", "https://en.wikipedia.org/wiki/Public_domain"),
    ("CC BY-SA 4.0", "javascript:alert(1)"),
])
def test_ambiguous_nonfree_or_mismatched_rights_leave_placeholder(name, url):
    record = page()
    metadata = record["imageinfo"][0]["extmetadata"]
    metadata["LicenseShortName"]["value"] = name
    metadata["LicenseUrl"]["value"] = url
    assert artwork_from_page(record, "wd:Q123") is None


def test_cc0_and_explicit_public_domain_mark_are_supported():
    record = page()
    metadata = record["imageinfo"][0]["extmetadata"]
    metadata["Artist"]["value"] = ""
    metadata["LicenseShortName"]["value"] = "CC0"
    metadata["LicenseUrl"]["value"] = "https://creativecommons.org/publicdomain/zero/1.0/"
    assert artwork_from_page(record, "wd:Q123")["license_name"] == "CC0 1.0"
    metadata["LicenseShortName"]["value"] = "Public domain"
    metadata["LicenseUrl"]["value"] = "https://creativecommons.org/publicdomain/mark/1.0/"
    metadata["Copyrighted"]["value"] = "False"
    assert artwork_from_page(record, "wd:Q123")["license_name"] == "Public domain"
    metadata["Copyrighted"]["value"] = "True"
    assert artwork_from_page(record, "wd:Q123") is None


@pytest.mark.parametrize("field,value", [
    ("thumburl", "https://evil.example/poster.jpg"),
    ("thumburl", "http://upload.wikimedia.org/poster.jpg"),
    ("thumburl", "https://upload.wikimedia.org:444/poster.jpg"),
    ("thumburl", "https://user@upload.wikimedia.org/poster.jpg"),
    ("descriptionurl", "https://en.wikipedia.org/wiki/File:Poster.jpg"),
    ("thumbmime", "image/gif"),
    ("thumbmime", "text/html"),
    ("badfile", True),
    ("filehidden", ""),
])
def test_unsafe_url_unusable_file_and_animated_media_rejected(field, value):
    record = page()
    record["imageinfo"][0][field] = value
    assert artwork_from_page(record, "wd:Q123") is None


def test_missing_attribution_and_deleted_files_are_not_shown():
    record = page()
    record["imageinfo"][0]["extmetadata"]["Artist"]["value"] = ""
    assert artwork_from_page(record, "wd:Q123") is None
    record = page()
    record["missing"] = True
    assert artwork_from_page(record, "wd:Q123") is None
    assert artwork_from_page({}, "wd:Q123") is None


@pytest.mark.parametrize("description", [
    "Inveraray Castle, a filming location.",
    "Photograph of the Bell Labs building used for the TV series.",
    "A model vehicle inspired by Wacky Races.",
    "Real events that inspired the film.",
    "This is not a film poster, but a photograph of the shrine.",
    "",
])
def test_related_photos_without_work_artwork_evidence_keep_placeholder(description):
    record = page()
    record["imageinfo"][0]["extmetadata"]["ImageDescription"]["value"] = description
    assert artwork_from_page(record, "wd:Q123") is None


@pytest.mark.parametrize("description,role", [
    ("The original theatrical release poster for Example (fictional fixture).", "poster"),
    ("A film still showing the protagonist (fictional fixture).", "still"),
    ("Title card from Example (fictional fixture).", "title_card"),
    ("Official key art for Example (fictional fixture).", "key_art"),
])
def test_artwork_role_requires_explicit_source_description(description, role):
    record = page()
    record["imageinfo"][0]["extmetadata"]["ImageDescription"]["value"] = description
    result = artwork_from_page(record, "wd:Q123")
    assert result["role"] == role
    assert result["role_evidence"] == description


def test_html_credit_becomes_plain_text_not_executable_html():
    assert plain_text('<p>A &amp; B</p><script>alert(1)</script><div>Photo</div>') == "A & B Photo"


def test_candidates_only_follow_p18_of_requested_work_not_logos_or_other_entities():
    def claim(value, rank="normal"):
        return {"rank": rank, "mainsnak": {"snaktype": "value", "datavalue": {"value": value}}}

    def fetch(endpoint, params):
        assert endpoint == WIKIDATA_API
        assert params["ids"] == "Q123|Q456"
        return {"entities": {
            "Q123": {"claims": {"P18": [claim("Old.jpg", "deprecated"), claim("Photo.jpg"), claim("Preferred.jpg", "preferred")],
                                 "P154": [claim("Logo.svg")]}},
            "Q456": {"claims": {"P154": [claim("Logo.svg")]}},
            "Q789": {"claims": {"P18": [claim("Unrelated.jpg")]}},
        }}
    assert image_candidates(["wd:Q123", "wd:Q456", "demo-en-1", "wd:Q123"], fetch) == {"wd:Q123": ["Preferred.jpg", "Photo.jpg"]}


def test_title_normalization_and_redirects_still_keep_work_identity():
    record = page()
    def fetch(endpoint, params):
        assert endpoint == COMMONS_API
        assert params["titles"] == "File:Example_photo.jpg|File:Missing.jpg"
        return {"query": {"normalized": [{"from": "File:Example_photo.jpg", "to": "File:Example photo.jpg"}],
                          "pages": [record, {"title": "File:Missing.jpg", "missing": True}]}}
    result = resolve_artwork({"wd:Q123": ["Example_photo.jpg"], "wd:Q456": ["Missing.jpg"]}, fetch)
    assert set(result) == {"wd:Q123"}


def test_rejected_first_choice_can_use_separately_licensed_second_image():
    missing = deepcopy(page())
    missing["title"] = "File:First.jpg"
    missing["imageinfo"][0]["extmetadata"]["LicenseShortName"]["value"] = "Fair use"
    result = resolve_artwork({"wd:Q123": ["First.jpg", "Example photo.jpg"]}, lambda *_: {"query": {"pages": [missing, page()]}})
    assert result["wd:Q123"]["filename"] == "File:Example photo.jpg"


def test_request_sizes_and_endpoint_allowlist_are_bounded():
    with pytest.raises(ValueError):
        image_candidates([f"wd:Q{i}" for i in range(1, 52)])
    with pytest.raises(ValueError):
        resolve_artwork({f"wd:Q{i}": [f"{i}.jpg"] for i in range(1, 7)})
    with pytest.raises(ValueError):
        api_json("https://evil.example/api", {})


def test_maxlag_respects_retry_after_without_treating_failure_as_empty(monkeypatch):
    class Response(BytesIO):
        headers = {"Retry-After": "12"}

    class Opener:
        calls = 0

        def open(self, request, timeout):
            self.calls += 1
            return Response(json.dumps({"error": {"code": "maxlag"}}).encode())

    opener = Opener()
    pauses = []
    monkeypatch.setattr(artwork, "build_opener", lambda *_: opener)
    monkeypatch.setattr(artwork.time, "sleep", pauses.append)
    with pytest.raises(artwork.ArtworkError, match="maxlag"):
        api_json(WIKIDATA_API, {"action": "wbgetentities", "ids": "Q123"})
    assert opener.calls == 3
    assert pauses == [12, 12]
