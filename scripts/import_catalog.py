"""Import permitted metadata only; never downloads dialogue or subtitle text.

Wikidata query pages are resumable and respect Retry-After. KOFA imports require
an official metadata CSV already downloaded by the operator, with its source URL.
All output remains under the project data directory. Standard library only.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import re
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
UA = "DramaLogue/0.1 (local educational CC0 metadata catalog; no dialogue collection)"
ENDPOINT = "https://query.wikidata.org/sparql"
BUCKETS = {
    "us-film": ("Q30", "Q1860", "Q11424", "en", "US", "film"),
    "uk-film": ("Q145", "Q1860", "Q11424", "en", "GB", "film"),
    "us-series": ("Q30", "Q1860", "Q5398426", "en", "US", "tv_series"),
    "uk-series": ("Q145", "Q1860", "Q5398426", "en", "GB", "tv_series"),
    "jp-film": ("Q17", "Q5287", "Q11424", "ja", "JP", "film"),
    "jp-series": ("Q17", "Q5287", "Q5398426", "ja", "JP", "tv_series"),
    "jp-anime": ("Q17", "Q5287", "Q63952888", "ja", "JP", "anime_series"),
    "kr-film": ("Q884", "Q9176", "Q11424", "ko", "KR", "film"),
    "kr-series": ("Q884", "Q9176", "Q5398426", "ko", "KR", "tv_series"),
}
COUNTRIES = {"Q30": "US", "Q145": "GB", "Q17": "JP", "Q884": "KR"}
LANGUAGES = {"Q1860": "en", "Q5287": "ja", "Q9176": "ko"}


def load(name, fallback):
    path = DATA / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else fallback


def save(name, data):
    DATA.mkdir(exist_ok=True)
    target = DATA / name
    temp = target.with_suffix(target.suffix + ".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(target)


def now():
    return datetime.now(timezone.utc).isoformat()


def request(url, attempts=3):
    """No redirects to arbitrary assets, no cookies, authentication, or HTML extraction."""
    for attempt in range(attempts):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/sparql-results+json, application/json"})
            with urllib.request.urlopen(req, timeout=65) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            if exc.code not in (429, 502, 503, 504) or attempt == attempts - 1:
                raise
            retry = exc.headers.get("Retry-After", "65")
            wait = max(65, min(180, int(retry) if retry.isdigit() else 65))
            print(f"HTTP {exc.code}: respecting Retry-After, waiting {wait}s", flush=True)
            time.sleep(wait)


def claims(entity, prop):
    return [s["mainsnak"]["datavalue"]["value"] for s in entity.get("claims", {}).get(prop, [])
            if s.get("rank") != "deprecated" and s.get("mainsnak", {}).get("snaktype") == "value"]


def ids(entity, prop):
    return [v["id"] for v in claims(entity, prop) if isinstance(v, dict) and "id" in v]


def normalise_entity(entity, bucket):
    _, _, _, language, _, media_type = BUCKETS[bucket]
    qid = entity.get("id", "")
    labels = {lang: val["value"] for lang, val in entity.get("labels", {}).items() if lang in ("ko", "en", "ja")}
    if not labels or not re.fullmatch(r"Q[1-9]\d*", qid):
        return None
    title = labels.get("ko") or labels.get(language) or labels.get("en") or next(iter(labels.values()))
    language_ids = set(ids(entity, "P364"))
    original_language = LANGUAGES.get(next(iter(language_ids))) if len(language_ids) == 1 else None
    original_titles = [v.get("text") for v in claims(entity, "P1476") if isinstance(v, dict) and v.get("language") == language]
    original_title = next((v for v in original_titles if v), labels.get(language))
    aliases = sorted(set([*labels.values(), *[v["value"] for lang, values in entity.get("aliases", {}).items() if lang in ("ko", "en", "ja") for v in values], *[v for v in original_titles if v]]))
    year_property = "P577"
    date_values = [v.get("time", "") for v in claims(entity, year_property) if isinstance(v, dict) and v.get("precision", 0) >= 9]
    if not date_values and media_type in ("tv_series", "anime_series"):
        year_property = "P580"
        date_values = [v.get("time", "") for v in claims(entity, year_property) if isinstance(v, dict) and v.get("precision", 0) >= 9]
    years = [int(v[1:5]) for v in date_values if re.match(r"\+\d{4}-", v)]
    episode_values = [int(float(v["amount"])) for v in claims(entity, "P1113") if isinstance(v, dict) and "amount" in v]
    types = ids(entity, "P31")
    if "Q63952888" in types:
        media_type = "anime_series"
    if media_type == "tv_series" and not types:
        media_type = "other"
    # Generic TV series metadata does not establish live-action production.
    evidence = f"https://www.wikidata.org/wiki/{qid}"
    provenance = {field: evidence for field in ("title", "aliases", "countries", "original_language", "year", "media_type")}
    provenance["media_type_note"] = "영화/애니메이션/TV 시리즈는 질의 분류 근거. 일반 TV 시리즈는 실사·애니메이션 구분 미확인."
    provenance["wikidata_bucket"] = bucket
    if years:
        provenance["year_property"] = year_property
    provenance["wikidata_instance_of"] = ",".join(types)
    provenance["wikidata_original_languages"] = ",".join(ids(entity, "P364"))
    imdb_ids = {value for value in claims(entity, "P345")
                if isinstance(value, str) and re.fullmatch(r"tt[0-9]{7,10}", value)}
    return {"id": f"wd:{qid}", "title": title, "original_title": original_title, "aliases": aliases,
            "imdb_id": next(iter(imdb_ids)) if len(imdb_ids) == 1 else None,
            "media_type": media_type, "countries": [COUNTRIES.get(v, v) for v in sorted(set(ids(entity, "P495")))],
            "original_language": original_language, "text_languages": [], "year": min(years) if years else None,
            "source_id": "wikidata", "source_url": evidence, "status": "metadata_only",
            "verified_episode_count": None, "declared_episode_count": episode_values[0] if len(set(episode_values)) == 1 else None,
            "is_demo": False, "provenance": provenance, "assets": []}


def query_page(bucket, cursor, limit):
    country, lang, kind, language, _, _ = BUCKETS[bucket]
    after = f'FILTER(STR(?item) > "http://www.wikidata.org/entity/{cursor}")' if cursor else ""
    query = f'''SELECT ?item (SAMPLE(?ko) AS ?ko_label) (SAMPLE(?en) AS ?en_label) (SAMPLE(?ja) AS ?ja_label)
      (GROUP_CONCAT(DISTINCT ?alias;separator="|") AS ?aliases)
      (SAMPLE(?original) AS ?original_title)
      (GROUP_CONCAT(DISTINCT STR(?country);separator="|") AS ?countries)
      (GROUP_CONCAT(DISTINCT STR(?language);separator="|") AS ?languages)
      (GROUP_CONCAT(DISTINCT STR(?type);separator="|") AS ?types)
      (GROUP_CONCAT(DISTINCT ?imdb;separator="|") AS ?imdb_ids)
      (MIN(?date) AS ?release_date) (SAMPLE(?episodes) AS ?episode_count)
    WHERE {{
      {{ SELECT DISTINCT ?item WHERE {{ ?item wdt:P495 wd:{country}; wdt:P364 wd:{lang}; wdt:P31/wdt:P279* wd:{kind}. {after} }} ORDER BY STR(?item) LIMIT {limit} }}
      OPTIONAL {{ ?item rdfs:label ?ko FILTER(LANG(?ko)="ko") }}
      OPTIONAL {{ ?item rdfs:label ?en FILTER(LANG(?en)="en") }}
      OPTIONAL {{ ?item rdfs:label ?ja FILTER(LANG(?ja)="ja") }}
      OPTIONAL {{ ?item skos:altLabel ?alias FILTER(LANG(?alias) IN ("ko","en","ja")) }}
      OPTIONAL {{ ?item wdt:P1476 ?original FILTER(LANG(?original)="{language}") }}
      OPTIONAL {{ ?item wdt:P495 ?country }} OPTIONAL {{ ?item wdt:P364 ?language }}
      OPTIONAL {{ ?item wdt:P31 ?type }} OPTIONAL {{ ?item wdt:P1113 ?episodes }}
      OPTIONAL {{ ?item wdt:P345 ?imdb FILTER(REGEX(STR(?imdb), "^tt[0-9]{{7,10}}$")) }}
      OPTIONAL {{ ?item p:P577/psv:P577 ?d. ?d wikibase:timeValue ?date; wikibase:timePrecision ?precision. FILTER(?precision>=9) }}
    }} GROUP BY ?item ORDER BY STR(?item)'''
    result = request(ENDPOINT + "?" + urllib.parse.urlencode({"query": query, "format": "json"}))
    entities = []
    for row in result["results"]["bindings"]:
        def val(key):
            return row.get(key, {}).get("value", "")
        entity = {"id": val("item").rsplit("/", 1)[-1], "labels": {}, "aliases": {}, "claims": {}}
        for code in ("ko", "en", "ja"):
            if val(code + "_label"):
                entity["labels"][code] = {"value": val(code + "_label")}
        entity["aliases"]["en"] = [{"value": a} for a in val("aliases").split("|") if a]
        def claim(prop, value):
            entity["claims"].setdefault(prop, []).append({"rank": "normal", "mainsnak": {"snaktype": "value", "datavalue": {"value": value}}})
        for field, prop in (("countries", "P495"), ("languages", "P364"), ("types", "P31")):
            for uri in val(field).split("|"):
                if uri:
                    claim(prop, {"id": uri.rsplit("/", 1)[-1]})
        for identifier in val("imdb_ids").split("|"):
            if identifier:
                claim("P345", identifier)
        if val("original_title"):
            claim("P1476", {"language": language, "text": val("original_title")})
        if val("release_date"):
            claim("P577", {"time": "+" + val("release_date").lstrip("+"), "precision": 9})
        if val("episode_count"):
            claim("P1113", {"amount": val("episode_count")})
        entities.append(entity)
    return entities


def import_wikidata(args):
    progress = load("import-progress.json", {})
    works = {w["id"]: w for w in load("catalog.json", [])}
    coverages = {c["scope"]: c for c in load("coverage.json", [])}
    selected = args.buckets.split(",") if args.buckets != "all" else list(BUCKETS)
    for index, bucket in enumerate(selected):
        country, lang, kind, _, _, _ = BUCKETS[bucket]
        state = progress.get(bucket, {"cursor": "", "pages": 0, "accepted": 0, "rejected": 0, "seen_ids": [], "complete": False})
        if args.restart:
            state = {"cursor": "", "pages": 0, "accepted": 0, "rejected": 0, "seen_ids": [], "complete": False}
        if state.get("complete"):
            print(f"{bucket}: completed query scope; use --restart to refresh", flush=True)
            continue
        try:
            for _ in range(args.max_pages):
                entities = query_page(bucket, state["cursor"], args.limit)
                qids = [entity["id"] for entity in entities]
                page_works = []
                for entity in entities:
                    work = normalise_entity(entity, bucket)
                    if work:
                        page_works.append(work)
                    else:
                        state["rejected"] += 1
                for work in page_works:
                    old = works.get(work["id"])
                    if old and old.get("media_type") == "anime_series":
                        work["media_type"] = "anime_series"
                    works[work["id"]] = work
                state["seen_ids"] = sorted(set(state.get("seen_ids", []) + [w["id"] for w in page_works]))
                state["accepted"] = len(state["seen_ids"])
                state["pages"] += 1
                state["cursor"] = qids[-1] if qids else state["cursor"]
                state["complete"] = len(qids) < args.limit
                state["checked_at"] = now()
                state.pop("error", None)
                progress[bucket] = state
                coverages[bucket] = {"source_id": "wikidata", "scope": bucket, "status": "complete_for_scope" if state["complete"] else "partial", "imported_count": state["accepted"], "checked_at": state["checked_at"], "note": f"Wikidata P495={country}, P364={lang}, P31/P279*={kind}. 메타데이터만 수입. {state['pages']}페이지, 제외 {state['rejected']}건. 이 조건에 누락된 작품·언어·유형은 포함하지 않으며 대사 확보를 뜻하지 않습니다."}
                save("catalog.json", sorted(works.values(), key=lambda w: w["id"]))
                save("coverage.json", list(coverages.values()))
                save("import-progress.json", progress)
                print(f"{bucket}: {state['accepted']} accepted, {state['rejected']} rejected, total unique {len(works)}, complete={state['complete']}", flush=True)
                if state["complete"]:
                    break
                if args.max_pages > 1:
                    time.sleep(args.delay)
        except Exception as exc:
            state["error"] = f"{type(exc).__name__}: {exc}"
            progress[bucket] = state
            coverages[bucket] = {"source_id": "wikidata", "scope": bucket, "status": "partial" if state["accepted"] else "blocked", "imported_count": state["accepted"], "checked_at": now(), "note": "메타데이터 조회가 완료되지 않았습니다. " + state["error"]}
            save("coverage.json", list(coverages.values()))
            save("import-progress.json", progress)
            print(f"{bucket}: {state['error']}", flush=True)
        if index < len(selected) - 1:
            time.sleep(args.delay)


def import_kofa(path: Path):
    resolved = path.resolve()
    if not resolved.is_relative_to(ROOT):
        raise ValueError("KOFA CSV must be placed inside D:/dramalogue before import")
    raw = resolved.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp949")
    rows = csv.DictReader(io.StringIO(text))
    names = rows.fieldnames or []
    title_key = next((k for k in names if k in ("제목", "자료명", "자료 명")), None)
    id_key = next((k for k in names if k in ("자료번호", "자료 번호")), None)
    work_key = next((k for k in names if k in ("관련영화작품코드", "관련영화작품 코드", "영화작품코드")), None)
    if not title_key or not id_key:
        raise ValueError(f"KOFA schema not verified; required 제목(또는 자료명)/자료번호. Found: {names}")
    # Keep actual asset metadata without inventing work titles from material titles.
    allowed_columns = ("자료구분", "자료명", "자료번호", "제목", "관련영화작품코드", "기타제목", "언어", "자막언어", "제작국가", "제작년도", "제작출판년도", "원본자료유형", "감독저자", "제작사출판사", "분량상영시간페이지", "소장처", "배가번호")
    records = []
    rejected = 0
    seen = set()
    for row in rows:
        ident = (row.get(id_key) or "").strip()
        if not ident or ident in seen:
            rejected += 1
            continue
        seen.add(ident)
        records.append({"source_asset_id": ident, "source_work_id": row.get(work_key) if work_key else None, "source_url": "https://www.data.go.kr/data/3059425/fileData.do", "metadata": {key: row.get(key) or None for key in allowed_columns if key in names}})
    save("kofa-assets.json", records)
    coverage = [c for c in load("coverage.json", []) if c["source_id"] != "kofa"]
    coverage.append({"source_id": "kofa", "scope": "2026-09-02 공식 소장자료목록DB 중 시나리오 CSV", "status": "complete_for_scope", "imported_count": len(records), "checked_at": now(), "note": f"파일 {resolved.name}의 자료 레코드 {len(records)}건, 중복/누락 제외 {rejected}건. 작품 수가 아님. 실제 CSV에 영화작품코드·제작국가·원어가 없어 작품 연결은 미확인입니다. 자료의 언어는 작품 원어를 뜻하지 않습니다. 대사 본문은 수집하지 않았습니다."})
    save("coverage.json", coverage)
    print(f"KOFA metadata assets={len(records)} rejected={rejected}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=("wikidata", "kofa"), default="wikidata")
    parser.add_argument("--buckets", default="all")
    parser.add_argument("--limit", type=int, choices=range(1, 501), default=200, metavar="1..500")
    parser.add_argument("--max-pages", type=int, default=1)
    parser.add_argument("--delay", type=int, default=65, help="seconds between SPARQL calls (minimum 65)")
    parser.add_argument("--restart", action="store_true")
    parser.add_argument("--file", type=Path)
    args = parser.parse_args()
    args.delay = max(65, args.delay)
    if args.max_pages < 1:
        parser.error("--max-pages must be positive")
    if args.provider == "kofa":
        if not args.file:
            parser.error("--file is required for the official KOFA metadata CSV")
        import_kofa(args.file)
    else:
        if args.buckets != "all" and any(b not in BUCKETS for b in args.buckets.split(",")):
            parser.error("Unknown bucket")
        import_wikidata(args)


if __name__ == "__main__":
    main()
