"""Application API and local production SPA delivery."""

from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend import catalog
from backend.adapters.dictionaries import LocalDictionaryProvider, meanings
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
    return meanings(request.language, request.words, request.mode)


@app.post("/api/search", response_model=SearchResult)
def find_examples(request: SearchRequest):
    try:
        return search(request, get_work=catalog.get_work, sources=catalog.sources_payload()["sources"])
    except InvalidSelection as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/recommendations", response_model=RecommendationResponse)
def recommend_expressions(request: RecommendationRequest):
    try:
        return recommend(request, get_work=catalog.get_work)
    except InvalidSelection as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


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


@app.get("/{path:path}", include_in_schema=False)
def serve_frontend(path: str):
    if path.startswith("api/") or path == "api":
        raise HTTPException(status_code=404, detail="API 경로가 없습니다.")
    if path == "favicon.svg" and (DIST / "favicon.svg").is_file():
        return FileResponse(DIST / "favicon.svg", media_type="image/svg+xml")
    if (DIST / "index.html").is_file():
        return FileResponse(DIST / "index.html")
    raise HTTPException(status_code=404, detail="화면 빌드가 없습니다. 개발 서버를 실행하거나 npm run build를 먼저 실행해 주세요.")
