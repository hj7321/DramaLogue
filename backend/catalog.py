"""Metadata-only catalogue. No dialogue, subtitle or screenplay text is stored here."""
from __future__ import annotations

import base64
from contextlib import closing
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile
import threading
import time
import unicodedata
from urllib.parse import urlsplit

from backend.adapters import sita, voa
from backend.data_files import read_snapshot, snapshot_path
from backend.models import SourceIndexLink, Work, WorkImage

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
HOSTED = os.environ.get("VERCEL") == "1"
_lock = threading.Lock()
_discovery_lock = threading.Lock()
_discovery_cache: dict[tuple[str, str, str], tuple[float, dict]] = {}
_signature: tuple = ()


def _read(name: str, default):
    path = snapshot_path(DATA / name)
    if not path.exists():
        return default
    return read_snapshot(path)


def _norm(value: str) -> str:
    return unicodedata.normalize("NFKC", value).casefold().strip()


def _title_matches(work: dict, query: str) -> bool:
    names = [work["title"], work.get("original_title") or "", *work.get("aliases", [])]
    compact = "".join(query.split())
    return any(query in _norm(name) or compact in "".join(_norm(name).split()) for name in names)


def _overlay_work(
    work: dict, source_links: dict | None = None, images: dict | None = None, imdb_ids: dict | None = None,
) -> dict:
    work = deepcopy(work)
    # Prefer a newly discovered title ID. Never guess from a label shared by remakes.
    current = work.pop("imdb_id", None)
    if (not work.get("is_demo") and work.get("source_id") == "wikidata"
            and re.fullmatch(r"wd:Q[1-9][0-9]*", work["id"])):
        if imdb_ids is None:
            imdb_ids = _read("work-imdb.json", {})
        for identifier in (current, imdb_ids.get(work["id"])):
            if isinstance(identifier, str) and re.fullmatch(r"tt[0-9]{7,10}", identifier):
                work["imdb_id"] = identifier
                break
    provenance = work.get("provenance", {})
    types = set(provenance.get("wikidata_instance_of", "").split(","))
    if work.get("media_type") == "other":
        if "Q63952888" in types:
            work["media_type"] = "anime_series"
        elif "Q5398426" in types or provenance.get("wikidata_bucket", "").endswith("-series"):
            work["media_type"] = "tv_series"
    links = (source_links if source_links is not None else _read("source-links.json", {})).get(work["id"], [])
    valid_links = []
    for item in links:
        try:
            link = SourceIndexLink.model_validate(item)
            url = urlsplit(link.url)
            if url.scheme == "https" and url.hostname and not url.username and not url.password:
                valid_links.append(link.model_dump())
        except (ValueError, TypeError):
            continue
    work["source_links"] = valid_links
    if work["id"] == sita.WORK_ID and any(
        link["source_id"] == sita.SOURCE_ID and link["url"] == sita.URL for link in valid_links
    ):
        source = next((s for s in _read("sources.json", []) if s["id"] == sita.SOURCE_ID), None)
        if source:
            work.update(status="original_verified", text_languages=["en"], assets=[{
                "id": "sita-official-en", "work_id": sita.WORK_ID, "source_id": sita.SOURCE_ID,
                "language": "en", "kind": "transcript", "edition": "제작자 공식 TXT",
                "has_timecodes": True, "accuracy": "전사 일부 검토 · 상영본 재생 위치 미확인",
                "source_url": sita.URL, "rights": source["rights"],
            }])
    elif (work["id"] in voa.LEVELS and work.get("source_id") == voa.SOURCE_ID
          and work.get("original_language") == "en"
          and work.get("source_url") == voa.DIRECTORIES[work["id"]]
          and any(link["source_id"] == voa.SOURCE_ID and link["url"] == work["source_url"] for link in valid_links)):
        source = next((s for s in _read("sources.json", []) if s["id"] == voa.SOURCE_ID), None)
        if source:
            assets = voa.assets(source["rights"], work["id"])
            work.update(status="original_verified", text_languages=["en"], verified_episode_count=len(assets), assets=assets)
            work["aliases"] = list(dict.fromkeys(work["aliases"] + [
                name for asset in assets for name in (
                    f"Lesson {asset['episode']}: {asset['episode_title']}", f"VOA {asset['episode']}화",
                )
            ]))
    if valid_links and work.get("status") == "metadata_only":
        work["status"] = "text_listed"
    # A source index does not verify dialogue, its language, episode count or rights.
    image = (images if images is not None else _read("work-images.json", {})).get(work["id"])
    if image:
        try:
            work["image"] = WorkImage.model_validate(image).model_dump()
        except (ValueError, TypeError):
            work.pop("image", None)
    return work


def save_discovered_works(works: list[dict]) -> int:
    """Atomically persist CC0 metadata independently of bulk import replacement."""
    global _signature
    validated = []
    for raw in works:
        work = Work.model_validate(raw).model_dump()
        if work["source_id"] != "wikidata" or not work["id"].startswith("wd:Q") or work["is_demo"]:
            raise ValueError("온라인 카탈로그에는 검증된 Wikidata 작품 메타데이터만 저장할 수 있습니다.")
        work.pop("image", None)
        work.pop("source_links", None)
        work["status"] = "metadata_only"
        work["assets"] = []
        work["text_languages"] = []
        work["verified_episode_count"] = None
        validated.append(work)
    if not validated:
        return 0
    DATA.mkdir(exist_ok=True)
    with _lock:
        existing = {w["id"]: w for w in _read("discovered-works.json", [])}
        all_ids = {w["id"] for w in _read("catalog.json", [])} | existing.keys()
        added = len({w["id"] for w in validated} - all_ids)
        existing.update({w["id"]: w for w in validated})
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", suffix=".tmp", prefix="discovered-works-", dir=DATA, delete=False) as handle:
                temp_path = Path(handle.name)
                json.dump(list(existing.values()), handle, ensure_ascii=False, indent=2)
                handle.write("\n")
            temp_path.replace(DATA / "discovered-works.json")
        finally:
            if temp_path is not None and temp_path.exists():
                temp_path.unlink()
        _signature = ()
    return added


def discover_catalog(q: str, language: str) -> dict:
    from backend.adapters.wikidata import discover_titles

    key = (str(DATA), _norm(q), language)
    if not _discovery_lock.acquire(blocking=False):
        return {"items": [], "status": "error", "issues": ["다른 온라인 작품 확인이 진행 중입니다. 완료 후 다시 시도해 주세요."], "added_count": 0}
    try:
        cached = _discovery_cache.get(key)
        if cached and time.monotonic() - cached[0] < 600:
            result = deepcopy(cached[1])
        else:
            result = discover_titles(q, language)
            if result["status"] == "complete":
                if len(_discovery_cache) >= 100:
                    _discovery_cache.pop(next(iter(_discovery_cache)))
                _discovery_cache[key] = (time.monotonic(), deepcopy(result))
        try:
            added = save_discovered_works(result["items"])
        except (OSError, ValueError):
            return {"items": [], "status": "error", "issues": [*result["issues"], "확인한 작품을 로컬 카탈로그에 저장하지 못했습니다. 저장 공간과 파일 권한을 확인해 주세요."], "added_count": 0}
        imdb_ids = _read("work-imdb.json", {})
        items = [_overlay_work(work, imdb_ids=imdb_ids) for work in result["items"]]
        return {**result, "items": items, "added_count": added}
    finally:
        _discovery_lock.release()


def _discovery_coverage() -> list[dict]:
    works = _read("discovered-works.json", [])
    if not works:
        return []
    checked = [w.get("provenance", {}).get("metadata_checked_at", "") for w in works]
    return [{"source_id": "wikidata", "scope": "사용자 요청 제목 · Wikidata 온라인 작품 확인", "status": "partial", "imported_count": len(works), "checked_at": max(checked) or None, "note": "요청한 제목 후보 중 제작 지역·원어·유형을 확인한 메타데이터입니다. 전체 작품 색인이 아니며 대사 확보를 뜻하지 않습니다."}]


def _connect() -> sqlite3.Connection:
    global _signature
    cache_dir = Path(tempfile.gettempdir()) / "dramalogue" if HOSTED else DATA
    cache_dir.mkdir(exist_ok=True)
    paths = [DATA / name for name in (
        "catalog.json", "educational-series.json", "voa-lessons.json", "voa-level2-lessons.json",
        "sources.json", "coverage.json", "discovered-works.json",
        "source-links.json", "work-images.json", "work-imdb.json", "import-progress.json",
    )]
    signature = tuple((p.stat().st_mtime_ns, p.stat().st_size) if p.exists() else (0, 0) for p in paths)
    connection = sqlite3.connect(cache_dir / "catalog.sqlite3", timeout=15)
    with _lock:
        connection.execute("CREATE TABLE IF NOT EXISTS works (id TEXT PRIMARY KEY, title_sort TEXT NOT NULL, search_text TEXT NOT NULL, language TEXT, media_type TEXT, payload TEXT NOT NULL)")
        connection.execute("CREATE TABLE IF NOT EXISTS registry (kind TEXT PRIMARY KEY, payload TEXT NOT NULL)")
        connection.execute("CREATE INDEX IF NOT EXISTS works_language_type ON works(language, media_type)")
        if signature != _signature:
            works_by_id = {w["id"]: w for w in _read("catalog.json", [])}
            for bucket, progress in _read("import-progress.json", {}).items():
                if bucket.endswith("-series"):
                    for identifier in progress.get("seen_ids", []):
                        if identifier in works_by_id and works_by_id[identifier].get("media_type") == "other":
                            works_by_id[identifier].setdefault("provenance", {})["wikidata_bucket"] = bucket
            for work in _read("discovered-works.json", []):
                previous = works_by_id.get(work["id"], {})
                merged = {**previous, **work}
                merged["aliases"] = sorted(set(previous.get("aliases", []) + work.get("aliases", [])))
                if previous.get("media_type") == "anime_series":
                    merged["media_type"] = "anime_series"
                works_by_id[work["id"]] = merged
            for work in _read("educational-series.json", []):
                works_by_id[work["id"]] = work
            links, images = _read("source-links.json", {}), _read("work-images.json", {})
            imdb_ids = _read("work-imdb.json", {})
            works = [_overlay_work(w, links, images, imdb_ids) for w in works_by_id.values()]
            with connection:
                connection.execute("DELETE FROM works")
                connection.executemany(
                    "INSERT OR REPLACE INTO works VALUES (?, ?, ?, ?, ?, ?)",
                    [(w["id"], _norm(w["title"]), _norm(" ".join([w["title"], w.get("original_title") or "", *w.get("aliases", [])])), w.get("original_language"), w["media_type"], json.dumps(w, ensure_ascii=False)) for w in works],
                )
                for kind, filename in (("sources", "sources.json"), ("coverage", "coverage.json")):
                    connection.execute("INSERT OR REPLACE INTO registry VALUES (?, ?)", (kind, json.dumps(_read(filename, []), ensure_ascii=False)))
            _signature = signature
    return connection


def _demo_works() -> list[dict]:
    from backend.domain.demo import get_demo_works
    return get_demo_works()


def get_work(work_id: str, mode: str) -> dict | None:
    if mode == "demo":
        return next((w for w in _demo_works() if w["id"] == work_id), None)
    with closing(_connect()) as connection:
        row = connection.execute("SELECT payload FROM works WHERE id = ?", (work_id,)).fetchone()
    return json.loads(row[0]) if row else None


def list_catalog(mode: str, language: str = "", q: str = "", media_type: str = "", country: str = "", status: str = "", cursor: str = "", limit: int = 24, text_language: str = "") -> dict:
    if mode == "demo":
        works = _demo_works()
    else:
        with closing(_connect()) as connection:
            works = [json.loads(row[0]) for row in connection.execute("SELECT payload FROM works ORDER BY title_sort, id")]
    query = _norm(q)
    items = [w for w in works if
             (not language or w.get("original_language") == language) and
             (not media_type or w["media_type"] == media_type) and
             (not country or country in w.get("countries", [])) and
             (not status or w.get("status") == status) and
             (not text_language or text_language in w.get("text_languages", [])) and
             (not query or _title_matches(w, query))]
    items.sort(key=lambda w: (0 if query and _norm(w["title"]) == query else 1, _norm(w["title"]), w["id"]))
    fingerprint = hashlib.sha256(json.dumps([mode, language, query, media_type, country, status, text_language]).encode()).hexdigest()[:12]
    offset = 0
    if cursor:
        try:
            token = json.loads(base64.urlsafe_b64decode(cursor.encode()).decode())
            if token["query"] == fingerprint and type(token["offset"]) is int:
                offset = max(0, int(token["offset"]))
        except (ValueError, KeyError, TypeError, UnicodeError):
            offset = 0
    limit = min(100, max(1, limit))
    end = offset + limit
    next_cursor = base64.urlsafe_b64encode(json.dumps({"query": fingerprint, "offset": end}).encode()).decode() if end < len(items) else None
    coverage = _read("coverage.json", []) if mode == "real" else [{"source_id": "demo", "scope": "직접 작성한 가상 작품 · 언어별 3편", "status": "demo", "imported_count": len(works), "checked_at": None, "note": "데모 데이터—실제 드라마 대사 아님. 실제 작품 목록과 분리됩니다."}]
    if mode == "real":
        coverage += _discovery_coverage()
    return {"items": items[offset:end], "next_cursor": next_cursor, "total": len(items), "coverage": coverage}


def sources_payload() -> dict:
    with closing(_connect()) as connection:
        entries = {row[0]: json.loads(row[1]) for row in connection.execute("SELECT kind, payload FROM registry")}
    return {"sources": entries.get("sources", []), "coverage": [*entries.get("coverage", []), *_discovery_coverage()], "providers": {"search_enabled": False, "explanation_enabled": False, "dictionaries": {"en": "미연결 · 직접 뜻 입력 가능", "ja": "미연결 · 직접 뜻 입력 가능", "ko": "미연결 · 직접 뜻 입력 가능"}}}


def _connect_assets() -> sqlite3.Connection:
    """Index permitted holding metadata lazily; never infer a movie identity."""
    connection = _connect()
    source = snapshot_path(DATA / "kofa-assets.json")
    signature = json.dumps([source.stat().st_mtime_ns, source.stat().st_size]) if source.exists() else "missing"
    with _lock:
        connection.execute("CREATE TABLE IF NOT EXISTS holding_assets (id TEXT PRIMARY KEY, title_sort TEXT NOT NULL, search_text TEXT NOT NULL, payload TEXT NOT NULL)")
        connection.execute("CREATE INDEX IF NOT EXISTS holding_assets_title ON holding_assets(title_sort, id)")
        connection.execute("CREATE TABLE IF NOT EXISTS asset_import_state (id TEXT PRIMARY KEY, signature TEXT NOT NULL)")
        previous = connection.execute("SELECT signature FROM asset_import_state WHERE id = 'kofa'").fetchone()
        if previous is None or previous[0] != signature:
            records = _read("kofa-assets.json", [])
            with connection:
                connection.execute("DELETE FROM holding_assets")
                connection.executemany("INSERT OR REPLACE INTO holding_assets VALUES (?, ?, ?, ?)", [
                    (record["source_asset_id"], _norm(record["metadata"].get("제목") or record["metadata"].get("자료명") or ""),
                     _norm(" ".join([record["source_asset_id"], record["metadata"].get("제목") or record["metadata"].get("자료명") or "", record["metadata"].get("기타제목") or ""])),
                     json.dumps(record, ensure_ascii=False)) for record in records
                ])
                connection.execute("INSERT OR REPLACE INTO asset_import_state VALUES ('kofa', ?)", (signature,))
    return connection


def list_assets(q: str = "", cursor: str = "", limit: int = 20) -> dict:
    """Source asset search stays separate from original-language work selection."""
    query = _norm(q)
    fingerprint = hashlib.sha256(query.encode()).hexdigest()[:12]
    offset = 0
    if cursor:
        try:
            token = json.loads(base64.urlsafe_b64decode(cursor.encode()).decode())
            if token["query"] == fingerprint and type(token["offset"]) is int:
                offset = max(0, token["offset"])
        except (ValueError, KeyError, TypeError, UnicodeError):
            offset = 0
    limit = min(100, max(1, limit))
    escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    where = "WHERE search_text LIKE ? ESCAPE '\\'" if query else ""
    params = [f"%{escaped}%"] if query else []
    with closing(_connect_assets()) as connection:
        total = connection.execute(f"SELECT COUNT(*) FROM holding_assets {where}", params).fetchone()[0]
        offset = min(offset, total)
        rows = connection.execute(f"SELECT payload FROM holding_assets {where} ORDER BY title_sort, id LIMIT ? OFFSET ?", [*params, limit, offset]).fetchall()
    end = offset + limit
    next_cursor = base64.urlsafe_b64encode(json.dumps({"query": fingerprint, "offset": end}).encode()).decode() if end < total else None
    return {"items": [json.loads(row[0]) for row in rows], "total": total, "next_cursor": next_cursor}
