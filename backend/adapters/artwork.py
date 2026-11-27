"""Optional Wikimedia artwork; metadata licences never imply dialogue rights.

Only an image explicitly linked by the work's Wikidata P18 claim is considered.
Commons file-specific licence metadata is checked before returning a remote URL.
No third-party image search, Wikipedia fair-use posters or binary caching occurs.
"""
from __future__ import annotations

from datetime import datetime, timezone
from html.parser import HTMLParser
import json
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

WIKIDATA_API = "https://www.wikidata.org/w/api.php"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "DramaLogue/0.1 (local educational catalogue; Wikimedia artwork metadata)"
MAX_RESPONSE_BYTES = 20 * 1024 * 1024


class ArtworkError(RuntimeError):
    """An upstream failure, not evidence that no image exists."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def api_json(endpoint: str, params: dict) -> dict:
    if endpoint not in (WIKIDATA_API, COMMONS_API):
        raise ValueError("Only fixed official Wikimedia API endpoints are allowed.")
    query = {"format": "json", "formatversion": "2", "maxlag": "5", **params}
    request = Request(endpoint + "?" + urlencode(query), headers={
        "User-Agent": USER_AGENT, "Accept": "application/json",
    })
    try:
        for attempt in range(3):
            with build_opener(_NoRedirect()).open(request, timeout=25) as response:
                raw = response.read(MAX_RESPONSE_BYTES + 1)
                retry_after = response.headers.get("Retry-After", "10")
            if len(raw) > MAX_RESPONSE_BYTES:
                raise ArtworkError("Wikimedia response exceeded the metadata size limit.")
            payload = json.loads(raw)
            if not isinstance(payload, dict):
                raise ArtworkError("Wikimedia returned invalid metadata; leave artwork unchanged.")
            error = payload.get("error", {})
            if error:
                code = error.get("code", "unknown")
                # Replication lag is temporary. Respect Retry-After, then stop rather
                # than raising maxlag or trying another endpoint around the limit.
                if code == "maxlag" and attempt < 2 and retry_after.isdigit() and int(retry_after) <= 30:
                    time.sleep(max(10, int(retry_after)))
                    continue
                safe_code = code if isinstance(code, str) and re.fullmatch(r"[a-z_-]{1,50}", code) else "unknown"
                raise ArtworkError(f"Wikimedia API error ({safe_code}); leave artwork unchanged.")
            return payload
        raise ArtworkError("Wikimedia artwork retry limit reached.")
    except HTTPError as exc:
        retry_after = exc.headers.get("Retry-After", "")
        raise ArtworkError(f"Wikimedia HTTP {exc.code}; Retry-After: {retry_after or 'unspecified'}") from exc
    except (URLError, TimeoutError, OSError, ValueError) as exc:
        raise ArtworkError("Wikimedia artwork metadata is temporarily unavailable.") from exc


class _PlainText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden += 1
        elif tag in ("br", "p", "div", "li"):
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.hidden = max(0, self.hidden - 1)
        elif tag in ("p", "div", "li"):
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def plain_text(value: str) -> str:
    parser = _PlainText()
    parser.feed(value)
    return " ".join("".join(parser.parts).split())


def _metadata(info: dict, key: str) -> str:
    value = info.get("extmetadata", {}).get(key, {}).get("value", "")
    return plain_text(value) if isinstance(value, str) else ""


def _safe_url(value: str, hosts: set[str]) -> bool:
    try:
        parsed = urlsplit(value)
        return (parsed.scheme == "https" and parsed.hostname in hosts
                and parsed.port in (None, 443) and not parsed.username and not parsed.password)
    except (TypeError, ValueError):
        return False


def _license(info: dict) -> tuple[str, str] | None:
    """Both the file's human label and an exact open-licence URL must agree."""
    name = _metadata(info, "LicenseShortName")
    url = _metadata(info, "LicenseUrl")
    if url.startswith("//creativecommons.org/"):
        url = "https:" + url
    elif url.startswith("http://creativecommons.org/"):
        url = "https://" + url[len("http://"):]
    if not _safe_url(url, {"creativecommons.org", "www.creativecommons.org"}):
        return None
    path = urlsplit(url).path.rstrip("/")
    match = re.fullmatch(r"/licenses/(by|by-sa)/(1\.0|2\.0|2\.5|3\.0|4\.0)", path)
    if match:
        expected = f"CC {match[1].upper()} {match[2]}"
        if name.casefold() == expected.casefold():
            return expected, url
    if path == "/publicdomain/zero/1.0" and name.casefold() in ("cc0", "cc0 1.0"):
        return "CC0 1.0", url
    # A bare "Public domain" label can mean US-only. Require an explicit mark.
    if (path == "/publicdomain/mark/1.0" and name.casefold() == "public domain"
            and _metadata(info, "Copyrighted").casefold() == "false"):
        return "Public domain", url
    return None


def _artwork_role(info: dict) -> tuple[str, str] | None:
    """P18 also contains locations and memorabilia; require explicit artwork type.

    The Commons file description must actually call the image a poster, still,
    title card or key art. A related building, event, actor or model photograph
    is not promoted to a work thumbnail merely because Wikidata links it.
    """
    description = _metadata(info, "ImageDescription")
    if not description or len(description) > 4000:
        return None
    if re.search(r"\b(?:not|isn.t|not actually)\s+(?:a\s+|an\s+)?(?:film\s+|movie\s+)?(?:poster|still|screenshot|title card|key art)\b", description, re.I):
        return None
    patterns = (
        ("poster", r"\b(?:film|movie|cinema|theatrical|release|promotional)(?:\s+release)?\s+poster\b|\bposter\s+(?:for|of)\s+(?:the\s+)?(?:film|movie)\b|(?:映画|영화|드라마).{0,80}(?:ポスター|포스터)"),
        ("still", r"\b(?:film|movie|production|publicity)\s+still\b|\b(?:still|screenshot|screen capture|frame)\s+from\b.{0,120}\b(?:film|movie|episode)\b|(?:映画|영화|드라마).{0,80}(?:スチール|스틸컷)"),
        ("title_card", r"\b(?:opening\s+)?title\s+(?:card|screen)\s+(?:from|for|of)\b|\b(?:film|movie)\s+title\s+card\b"),
        ("key_art", r"\b(?:official\s+)?key\s+art\s+(?:for|of)\b"),
    )
    for role, pattern in patterns:
        if re.search(pattern, description, re.I):
            return role, description
    return None


def artwork_from_page(page: dict, work_id: str) -> dict | None:
    if not re.fullmatch(r"wd:Q[1-9]\d*", work_id) or "missing" in page or page.get("ns") != 6:
        return None
    entries = page.get("imageinfo", [])
    if not entries or not isinstance(entries[0], dict):
        return None
    info = entries[0]
    if "filehidden" in info or info.get("badfile"):
        return None
    permitted = _license(info)
    role = _artwork_role(info)
    if not permitted or not role:
        return None
    url = info.get("thumburl") or info.get("url") or ""
    mime = info.get("thumbmime") if info.get("thumburl") else info.get("mime")
    if mime not in ("image/jpeg", "image/png", "image/webp"):
        return None
    if not _safe_url(url, {"upload.wikimedia.org", "thumb.wikimedia.org"}):
        return None
    source = info.get("descriptionurl", "")
    if not _safe_url(source, {"commons.wikimedia.org"}) or not urlsplit(source).path.startswith("/wiki/File:"):
        return None
    artist = _metadata(info, "Artist")
    credit = _metadata(info, "Credit")
    # Attribution-required files with missing authors cannot be used safely.
    if permitted[0].startswith("CC BY") and not artist:
        return None
    attribution = artist or credit or "Wikimedia Commons"
    if credit and credit not in attribution and credit.casefold() != "own work":
        attribution += " · " + credit
    if len(attribution) > 4000:
        return None
    return {
        "url": url, "source_url": source, "license_name": permitted[0],
        "license_url": permitted[1], "attribution": attribution,
        "kind": "representative_image", "filename": page.get("title", ""),
        "role": role[0], "role_evidence": role[1], "role_evidence_url": source,
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "evidence_url": f"https://www.wikidata.org/wiki/{work_id[3:]}",
    }


def image_candidates(work_ids: list[str], fetch=api_json) -> dict[str, list[str]]:
    """At most 50 known works per official API request; P154 logos are excluded."""
    valid = [identifier for identifier in dict.fromkeys(work_ids)
             if re.fullmatch(r"wd:Q[1-9]\d*", identifier)]
    if len(valid) > 50:
        raise ValueError("Artwork metadata requests are limited to 50 works.")
    if not valid:
        return {}
    payload = fetch(WIKIDATA_API, {"action": "wbgetentities", "ids": "|".join(v[3:] for v in valid), "props": "claims"})
    candidates: dict[str, list[str]] = {}
    for identifier in valid:
        entity = payload.get("entities", {}).get(identifier[3:], {})
        statements = entity.get("claims", {}).get("P18", [])
        filenames = []
        for statement in sorted(statements, key=lambda s: s.get("rank") != "preferred"):
            snak = statement.get("mainsnak", {})
            filename = snak.get("datavalue", {}).get("value")
            if (statement.get("rank") != "deprecated" and snak.get("snaktype") == "value"
                    and isinstance(filename, str) and 0 < len(filename) <= 240
                    and "|" not in filename and not any(ord(c) < 32 for c in filename)):
                filenames.append(filename)
        if filenames:
            candidates[identifier] = list(dict.fromkeys(filenames))[:2]
    return candidates


def resolve_artwork(candidates: dict[str, list[str]], fetch=api_json) -> dict[str, dict]:
    """Small Commons batches because extmetadata is an expensive API property."""
    filenames = list(dict.fromkeys(filename for values in candidates.values() for filename in values))
    if len(filenames) > 5:
        raise ValueError("Resolve at most five Commons files per request.")
    if not filenames:
        return {}
    payload = fetch(COMMONS_API, {
        "action": "query", "prop": "imageinfo", "titles": "|".join("File:" + value for value in filenames),
        "redirects": "1", "iiprop": "url|mime|thumbmime|extmetadata|badfile",
        "iiurlwidth": "640", "iiextmetadatalanguage": "en",
        "iiextmetadatafilter": "LicenseShortName|LicenseUrl|Artist|Credit|Copyrighted|AttributionRequired|ImageDescription",
    })
    query = payload.get("query", {})
    translations = {v["from"]: v["to"] for v in [*query.get("normalized", []), *query.get("redirects", [])]}
    pages = query.get("pages", [])
    if isinstance(pages, dict):
        pages = list(pages.values())
    by_title = {page.get("title"): page for page in pages}
    resolved = {}
    for identifier, choices in candidates.items():
        for filename in choices:
            title = "File:" + filename
            for _ in range(3):
                title = translations.get(title, title)
            result = artwork_from_page(by_title.get(title, {}), identifier)
            if result:
                resolved[identifier] = result
                break
    return resolved
