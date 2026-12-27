"""Application API and local production SPA delivery."""

from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from backend import catalog
from backend.adapters import sita, voa
from backend.adapters.transcripts import reviewed_sources
from backend.adapters.providers import ProviderUnavailable
from backend.adapters.dictionaries import LocalDictionaryProvider, meanings
from backend.domain.rights import permitted
from backend.domain.search import InvalidSelection, demo_source, search
from backend.domain.recommendations import recommend
from backend.models import CatalogDiscoveryRequest, MeaningRequest, RecommendationRequest, RecommendationResponse, SearchRequest, SearchResult

app = FastAPI(title="DramaLogue", version="0.1.0", docs_url="/api/docs", openapi_url="/api/openapi.json")
app.add_middleware(CORSMiddleware, allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"], allow_credentials=False, allow_methods=["GET", "POST"], allow_headers=["Content-Type"])


@app.get("/api/health")
def health():
    return {"status": "ok", "version": "0.1.0"}


@app.get("/api/catalog")
def list_catalog(
    mode: Literal["real", "demo"] = "real",
    language: Literal["en", "ja", "ko"] = "en",
    q: str = Query(default="", max_length=200),
    media_type: str = Query(default="", max_length=40),
    country: str = Query(default="", max_length=10),
    status: str = Query(default="", max_length=40),
    text_language: str = Query(default="", max_length=10),
    cursor: str = Query(default="", max_length=200),
    limit: int = Query(default=24, ge=1, le=100),
):
    try:
        return catalog.list_catalog(mode=mode, language=language, q=q, media_type=media_type, country=country, status=status, cursor=cursor, limit=limit, text_language=text_language)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="카탈로그 조회 조건이 올바르지 않습니다.") from exc


@app.post("/api/catalog/discover")
def discover_catalog(request: CatalogDiscoveryRequest):
    if catalog.HOSTED:
        raise HTTPException(status_code=503, detail="온라인 작품 추가는 로컬 앱에서 사용할 수 있습니다.")
    return catalog.discover_catalog(request.q, request.language)


@app.get("/api/sources")
def sources():
    payload = catalog.sources_payload()
    payload["providers"] = {
        "search_enabled": False,
        "explanation_enabled": False,
        "catalog_discovery_enabled": not catalog.HOSTED,
        "sita_configured": sita.configured(),
        "sita_scope": sita.source().scope_counts(),
        "voa_configured": voa.source().configured,
        "voa_scope": voa.scope_counts(),
        "voa_level2_scope": voa.scope_counts(2),
        "dictionaries": {language: LocalDictionaryProvider(language).status() for language in ("en", "ja", "ko")},
        "dictionary_details": {language: LocalDictionaryProvider(language).details() for language in ("en", "ja", "ko")},
    }
    return payload


@app.get("/api/assets")
def list_assets(q: str = Query(default="", max_length=200),
                cursor: str = Query(default="", max_length=200),
                limit: int = Query(default=20, ge=1, le=100)):
    return catalog.list_assets(q=q, cursor=cursor, limit=limit)


@app.post("/api/meanings")
def find_meanings(request: MeaningRequest):
    result = meanings(request.language, request.words, request.mode, request.explanation_language)
    if request.mode == "real" and request.language == "en":
        providers = reviewed_sources(request.voa_episode, request.voa_level2_episode)
        # Insert the first selected work's sense at the top last.
        for work_id in reversed(dict.fromkeys(request.work_ids)):
            source = providers.get(work_id)
            if source:
                work = catalog.get_work(work_id, "real")
                asset = source.asset_for(work) if work else None
                if asset and all(permitted(asset["rights"], action) for action in ("display_excerpt", "translate")):
                    source.add_reviewed_meanings(result["items"])
    return result


@app.post("/api/search", response_model=SearchResult)
def find_examples(request: SearchRequest, response: Response):
    try:
        result = search(request, get_work=catalog.get_work, sources=catalog.sources_payload()["sources"])
    except InvalidSelection as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    ttl = 0
    if result.status in {"complete", "no_results"}:
        if result.is_demo:
            ttl = 60 * 60
        elif result.searched_work_ids == [sita.WORK_ID]:
            ttl = sita.transcript.remaining_cache_seconds()
    examples = [*result.selected_examples, *result.supplement_examples]
    if any(not (e.rights.persist_text and e.rights.retain_url and e.rights.display_excerpt)
           or e.rights.expires_at is not None for e in examples) or any(not link.retain_url for link in result.links):
        ttl = 0
    response.headers["Cache-Control"] = f"private, max-age={ttl}" if ttl else "no-store"
    return result


@app.post("/api/recommendations", response_model=RecommendationResponse)
def recommend_expressions(request: RecommendationRequest):
    try:
        return recommend(request, get_work=catalog.get_work)
    except InvalidSelection as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ProviderUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/api/demo/{work_id}")
def demo_provenance(work_id: str):
    payload = demo_source(work_id)
    if payload is None:
        raise HTTPException(status_code=404, detail="데모 자료가 없습니다.")
    return payload


DIST = Path(__file__).resolve().parents[1] / "frontend" / "dist"
if (DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")
if (DIST / "fonts").is_dir():
    app.mount("/fonts", StaticFiles(directory=DIST / "fonts"), name="fonts")
if (DIST / "scenes").is_dir():
    app.mount("/scenes", StaticFiles(directory=DIST / "scenes"), name="scenes")


@app.get("/{path:path}", include_in_schema=False)
def serve_frontend(path: str):
    if path.startswith("api/") or path == "api":
        raise HTTPException(status_code=404, detail="API 경로가 없습니다.")
    if path == "favicon.svg" and (DIST / "favicon.svg").is_file():
        return FileResponse(DIST / "favicon.svg", media_type="image/svg+xml")
    index = DIST / "index.html"
    if index.is_file():
        # Packaged files can share a timestamp and size across releases even when Vite's hashes change.
        return HTMLResponse(index.read_bytes(), headers={"Cache-Control": "no-store"})
    raise HTTPException(status_code=404, detail="화면 빌드가 없습니다. 개발 서버를 실행하거나 npm run build를 먼저 실행해 주세요.")
