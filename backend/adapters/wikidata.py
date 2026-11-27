"""Explicit, bounded discovery of CC0 work metadata from Wikidata's official API.

This adapter never requests scripts, subtitle files, images or third-party pages.
Search hits alone do not establish a work's country, original language or type.
"""
from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import json
import re
import threading
import time
import unicodedata

import httpx

from scripts.import_catalog import ids, normalise_entity

API = "https://www.wikidata.org/w/api.php"
USER_AGENT = "DramaLogue/0.1 (local educational CC0 work metadata; no dialogue collection)"
QID = re.compile(r"Q[1-9]\d*\Z")
ROOT_TYPES = {"Q11424": "film", "Q5398426": "tv_series", "Q63952888": "anime_series"}
LANGUAGE_IDS = {"en": "Q1860", "ja": "Q5287", "ko": "Q9176"}
COUNTRY_BUCKETS = {"en": {"Q30": "us", "Q145": "uk"}, "ja": {"Q17": "jp"}, "ko": {"Q884": "kr"}}
MAX_CANDIDATES = 24
MAX_CLASS_NODES = 48
MAX_CLASS_DEPTH = 3
MAX_RESPONSE_BYTES = 4_000_000
_api_lock = threading.Lock()
_cooldown_until = 0.0
_last_api_request = 0.0


class DiscoveryError(Exception):
    """A safe, user-facing upstream failure; no raw upstream response is exposed."""


class DiscoveryRateLimited(DiscoveryError):
    pass


class DiscoveryAccessDenied(DiscoveryRateLimited):
    pass


def _defer_requests(retry_after: str | None):
    global _cooldown_until
    delay = 60.0
    if retry_after:
        try:
            delay = float(retry_after)
        except ValueError:
            try:
                delay = (parsedate_to_datetime(retry_after) - datetime.now(timezone.utc)).total_seconds()
            except (ValueError, TypeError, OverflowError):
                pass
    _cooldown_until = max(_cooldown_until, time.monotonic() + max(1, delay))


def _norm(value: str) -> str:
    return "".join(unicodedata.normalize("NFKC", value).casefold().split())


class _WikidataReader:
    def __init__(self, client: httpx.Client, pause_seconds: float = 0.2):
        self.client = client
        self.pause_seconds = pause_seconds
        self.last_request = 0.0
        self.deadline = time.monotonic() + 40

    def request(self, **params) -> dict:
        global _last_api_request
        with _api_lock:
            if time.monotonic() < _cooldown_until:
                raise DiscoveryRateLimited("Wikidata 요청 대기 중입니다. 제공자가 안내한 재시도 시간 이후 다시 확인해 주세요.")
            pause = self.pause_seconds - (time.monotonic() - _last_api_request)
            if pause > 0:
                time.sleep(pause)
            _last_api_request = time.monotonic()
            return self._request(**params)

    def _request(self, **params) -> dict:
        remaining = self.deadline - time.monotonic()
        if remaining < 1:
            raise DiscoveryError("온라인 작품 확인 시간 한도에 도달했습니다. 잠시 후 다시 시도해 주세요.")
        pause = self.pause_seconds - (time.monotonic() - self.last_request)
        if pause > 0:
            time.sleep(pause)
        self.last_request = time.monotonic()
        try:
            with self.client.stream("GET", API, params={"format": "json", "maxlag": 5, **params}, timeout=min(8, remaining)) as response:
                if response.status_code == 403:
                    _defer_requests(response.headers.get("Retry-After") or "900")
                    raise DiscoveryAccessDenied("Wikidata가 현재 자동 접근을 제한했습니다(HTTP 403). 다른 경로로 우회하지 않고 확인을 중단했습니다. 기존 카탈로그는 계속 사용할 수 있습니다.")
                if response.status_code in (429, 503):
                    _defer_requests(response.headers.get("Retry-After"))
                    raise DiscoveryRateLimited("Wikidata 요청 한도 또는 서버 부하로 확인을 중단했습니다. 안내된 대기 시간 후 다시 시도해 주세요.")
                if response.status_code != 200:
                    raise DiscoveryError(f"Wikidata 응답 오류(HTTP {response.status_code})로 일부 작품을 확인하지 못했습니다.")
                content = bytearray()
                for chunk in response.iter_bytes():
                    content.extend(chunk)
                    if len(content) > MAX_RESPONSE_BYTES:
                        raise DiscoveryError("Wikidata 응답 크기가 확인 한도를 초과했습니다.")
                data = json.loads(content)
                retry_after = response.headers.get("Retry-After")
        except (httpx.HTTPError, ValueError) as exc:
            raise DiscoveryError("Wikidata에 연결하지 못했거나 응답을 읽을 수 없습니다. 기존 작품 목록은 계속 사용할 수 있습니다.") from exc
        if not isinstance(data, dict):
            raise DiscoveryError("Wikidata의 응답 형식을 확인할 수 없습니다.")
        if data.get("error"):
            if isinstance(data["error"], dict) and data["error"].get("code") in ("maxlag", "ratelimited"):
                _defer_requests(retry_after)
                raise DiscoveryRateLimited("Wikidata 서버 부하로 확인을 중단했습니다. 잠시 후 다시 시도해 주세요.")
            raise DiscoveryError("Wikidata가 현재 요청을 처리하지 못했습니다. 잠시 후 다시 시도해 주세요.")
        return data

    def entities(self, identifiers: list[str], *, classes: bool = False) -> dict:
        if not identifiers:
            return {}
        qids = list(dict.fromkeys(qid for qid in identifiers if QID.fullmatch(qid)))[:MAX_CLASS_NODES]
        if not qids:
            return {}
        data = self.request(action="wbgetentities", ids="|".join(qids), props="claims" if classes else "labels|aliases|claims", languages="ko|en|ja")
        entities = data.get("entities")
        if not isinstance(entities, dict):
            raise DiscoveryError("Wikidata 작품 상세 응답을 확인할 수 없습니다.")
        return {qid: entity for qid, entity in entities.items() if qid in qids and isinstance(entity, dict) and entity.get("id") == qid and "missing" not in entity}

    def classify(self, entities: dict) -> tuple[dict[str, set[str]], list[str]]:
        """Follow bounded P279 evidence, never infer TV/live-action from a title."""
        graph: dict[str, list[str]] = {}
        roots = {qid: set(ids(entity, "P31")) for qid, entity in entities.items()}
        frontier = set().union(*roots.values()) if roots else set()
        visited = set(ROOT_TYPES)
        issues = []
        for _ in range(MAX_CLASS_DEPTH):
            pending = sorted(frontier - visited)
            if not pending:
                break
            room = MAX_CLASS_NODES - len(graph)
            if room <= 0:
                issues.append("작품 유형 확인 한도에 도달해 일부 후보를 제외했습니다.")
                break
            if len(pending) > room:
                issues.append("작품 유형 후보가 많아 일부 유형만 확인했습니다.")
            pending = pending[:room]
            try:
                classes = self.entities(pending, classes=True)
            except DiscoveryError as exc:
                issues.append(str(exc))
                break
            visited.update(pending)
            frontier = set()
            for qid in pending:
                parents = ids(classes.get(qid, {}), "P279")
                graph[qid] = parents
                frontier.update(parents)

        def ancestors(start: set[str]) -> set[str]:
            found = set(start)
            pending = list(start)
            while pending:
                for parent in graph.get(pending.pop(), []):
                    if parent not in found:
                        found.add(parent)
                        pending.append(parent)
            return found

        return {qid: ancestors(types) for qid, types in roots.items()}, issues

    def resolve(self, qids: list[str], language: str, query: str | None = None) -> dict:
        try:
            entities = self.entities(qids[:MAX_CANDIDATES])
        except DiscoveryError as exc:
            return {"items": [], "status": "error", "issues": [str(exc)]}
        types_by_work, issues = self.classify(entities)
        missing = set(qids) - entities.keys()
        if missing:
            issues.append(f"Wikidata에서 후보 {len(missing)}개의 상세 식별 정보를 확인하지 못했습니다.")
        items = []
        excluded = 0
        for qid in qids:
            entity = entities.get(qid)
            if entity is None:
                continue
            languages = set(ids(entity, "P364"))
            matching_countries = set(ids(entity, "P495")) & COUNTRY_BUCKETS[language].keys()
            types = types_by_work.get(qid, set())
            if "Q63952888" in types:
                media = "anime_series"
            elif "Q5398426" in types:
                media = "tv_series"
            elif "Q11424" in types:
                media = "film"
            else:
                media = None
            if languages != {LANGUAGE_IDS[language]} or not matching_countries or media is None:
                excluded += 1
                continue
            prefix = COUNTRY_BUCKETS[language][sorted(matching_countries)[0]]
            suffix = "anime" if language == "ja" and media == "anime_series" else "film" if media == "film" else "series"
            try:
                work = normalise_entity(entity, f"{prefix}-{suffix}")
            except (KeyError, TypeError, ValueError, OverflowError):
                work = None
            if work is None:
                excluded += 1
                continue
            # Search engines may suggest a typo correction; only actual labels/aliases
            # that contain this title query are persisted as its matching results.
            names = [work["title"], work.get("original_title") or "", *work["aliases"]]
            if query and not any(_norm(query) in _norm(name) for name in names):
                excluded += 1
                continue
            work["media_type"] = media
            work["provenance"]["wikidata_type_ancestors"] = ",".join(sorted(types))
            work["provenance"]["metadata_checked_at"] = datetime.now(timezone.utc).isoformat()
            work["provenance"]["discovery_scope"] = "사용자가 요청한 제목 후보만 확인 · 전체 작품 색인 아님"
            items.append(work)
        if excluded:
            issues.append(f"후보 {excluded}개는 제목·제작 지역·단일 원어·영화/TV 유형을 지원 범위로 확인하지 못해 추가하지 않았습니다.")
        # Filtering out unrelated entities is expected; only upstream/type-fetch
        # failures make a technically incomplete result.
        partial = any("Wikidata" in issue or "한도" in issue or "유형만" in issue for issue in issues)
        return {"items": items, "status": "partial" if partial else "complete", "issues": issues}

    def discover(self, query: str, language: str) -> dict:
        identifiers = []
        issues = []
        succeeded = 0
        limited = False
        for search_language in dict.fromkeys([language, "ko", "en", "ja"]):
            try:
                data = self.request(action="wbsearchentities", search=query, language=search_language, uselang="ko", type="item", limit=8)
                hits = data.get("search")
                if not isinstance(hits, list):
                    raise DiscoveryError("Wikidata 제목 검색 응답을 확인할 수 없습니다.")
                succeeded += 1
                limited = limited or "search-continue" in data
                for hit in hits:
                    qid = hit.get("id", "") if isinstance(hit, dict) else ""
                    if QID.fullmatch(qid) and qid not in identifiers:
                        identifiers.append(qid)
            except DiscoveryRateLimited as exc:
                issues.append(f"{search_language} 제목 검색: {exc}")
                return {"items": [], "status": "partial" if succeeded else "error", "issues": issues}
            except DiscoveryError as exc:
                issues.append(f"{search_language} 제목 검색: {exc}")
        if not identifiers:
            return {"items": [], "status": "error" if not succeeded else "partial" if issues else "complete", "issues": issues}
        result = self.resolve(identifiers[:MAX_CANDIDATES], language, query)
        if issues and result["status"] == "complete":
            result["status"] = "partial"
        if limited:
            issues.append("제목 후보가 많아 언어별 상위 8개만 확인했습니다. 더 구체적인 제목으로 다시 찾을 수 있습니다.")
            if result["status"] == "complete":
                result["status"] = "partial"
        result["issues"] = list(dict.fromkeys([*issues, *result["issues"]]))
        return result


def discover_titles(query: str, language: str, *, transport=None) -> dict:
    if language not in LANGUAGE_IDS or not query.strip() or len(query) > 120:
        raise ValueError("온라인 작품 검색 조건이 올바르지 않습니다.")
    with httpx.Client(headers={"User-Agent": USER_AGENT, "Accept": "application/json"}, follow_redirects=False, transport=transport) as client:
        return _WikidataReader(client, pause_seconds=0 if transport is not None else 0.2).discover(query.strip(), language)


def resolve_works(qids: list[str], language: str, *, transport=None) -> dict:
    """Operator helper for explicitly chosen QIDs, with the same scope validation."""
    if language not in LANGUAGE_IDS or not qids or len(qids) > MAX_CANDIDATES or any(not QID.fullmatch(qid) for qid in qids):
        raise ValueError("확인할 Wikidata 작품 ID/언어가 올바르지 않습니다.")
    with httpx.Client(headers={"User-Agent": USER_AGENT, "Accept": "application/json"}, follow_redirects=False, transport=transport) as client:
        return _WikidataReader(client, pause_seconds=0 if transport is not None else 0.2).resolve(list(dict.fromkeys(qids)), language)
