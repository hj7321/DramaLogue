"""Work-bound recommendations from rights-cleared, sense-reviewed evidence only.

Frequency alone cannot distinguish everyday usage from specialist senses. The
initial provider therefore uses an editorial allowlist and verifies every item
against either the official transcript or the selected demo source.
"""

from backend.adapters.providers import ProviderUnavailable
from backend.adapters.reviewed import match_expression
from backend.adapters.transcripts import reviewed_sources
from backend.adapters.vocabulary import CEFR_URL, FREQUENCY_URL, vocabulary_evidence
from backend.domain.analyzers import analyzer_status, match_word
from backend.domain.demo import DEMO_EXPRESSIONS, DEMO_NOTE, ENGLISH_DEMO_MEANINGS, SENSES, get_demo_lines
from backend.domain.rights import permitted
from backend.domain.search import InvalidSelection
from backend.models import RecommendationRequest, RecommendationResponse

MAX_RECOMMENDATIONS = 24
METHOD = {
    "label": "DramaLogue 일상 표현 선정 · 자체 난이도",
    "description": "생활 속 사용 장면과 뜻을 검토한 표현만 고릅니다. 난이도는 친숙도·추상성·관용적 의미를 기준으로 직접 분류했으며 CEFR·JLPT·TOPIK 공식 등급이 아닙니다. 빈도만으로 난이도나 일상성을 판정하지 않습니다.",
    "source_urls": ["/api/demo/rights", CEFR_URL, FREQUENCY_URL],
}


def _real_recommendations(request, works):
    providers = reviewed_sources(request.voa_episode, request.voa_level2_episode)
    urls, scopes, checked, issues = [], [], [], []
    grouped = {}
    for work in works:
        source = providers.get(work["id"])
        asset = source.asset_for(work) if source else None
        if not source or not asset or not all(permitted(asset["rights"], key) for key in ("auto_access", "display_excerpt", "translate")):
            issues.append(f"{work['title']} · 이 작품에서 추천할 수 있는 표현 자료가 아직 없습니다.")
            continue
        if not source.configured:
            issues.append("공식 전사 요청 간격을 조율하는 서버 설정이 필요합니다.")
            continue
        try:
            lines, _ = source.transcript.read()
        except ProviderUnavailable as exc:
            if len(works) == 1:
                raise
            issues.append(str(exc))
            continue
        urls.append(source.url)
        scopes.append(source.scope)
        checked.append(work["id"])
        for expression in source.expressions:
            if expression.level != request.difficulty or request.kind not in ("all", expression.kind):
                continue
            evidence = [
                {"work_id": work["id"], "work_title": work["title"], "source_url": asset["source_url"],
                 "example_id": source.example_id(frame)}
                for frame in expression.frames
                if match_expression(expression, lines[frame], expression.word)
            ]
            if evidence:
                key = (expression.word, expression.meanings[0], expression.kind)
                if key in grouped:
                    grouped[key]["evidence"].extend(evidence)
                    continue
                grouped[key] = {
                    "id": source.reviewed_id(expression), "dictionary_candidate_id": source.preferred_id(expression),
                    "word": expression.word, "meaning": expression.meanings[0],
                    "difficulty": expression.level, "kind": expression.kind,
                    "everyday_reason": expression.everyday, "difficulty_reason": expression.difficulty,
                    "evidence": evidence,
                    **vocabulary_evidence(expression.word, "en", expression.kind),
                }
    items = list(grouped.values())
    method = {**METHOD, "source_urls": [*urls, CEFR_URL, FREQUENCY_URL]}
    return RecommendationResponse(
        is_demo=False, method=method, status="ready" if items else "empty" if checked else "blocked",
        notice="\n".join(scopes) if checked else "선택한 작품에서 추천할 수 있는 표현을 확인하지 못했어요.",
        items=items, issues=issues,
        coverage={"eligible_count": len(items), "returned_count": len(items), "work_ids": checked},
    )


def recommend(request: RecommendationRequest, *, get_work) -> RecommendationResponse:
    works = []
    for identifier in request.work_ids:
        work = get_work(identifier, request.mode)
        if work is None or bool(work.get("is_demo")) != (request.mode == "demo"):
            raise InvalidSelection("선택한 작품이 현재 모드의 카탈로그에 없습니다.")
        if work.get("original_language") != request.language:
            raise InvalidSelection("선택한 작품의 확인된 언어가 학습 언어와 맞지 않습니다.")
        works.append(work)

    base = {"is_demo": request.mode == "demo", "method": METHOD}
    if request.mode == "real":
        return _real_recommendations(request, works)

    if request.language in {"ja", "ko"} and analyzer_status(request.language) != "ready":
        return RecommendationResponse(
            **base, status="blocked", items=[], notice="표현의 실제 등장을 확인할 수 없어요.",
            issues=["형태소 분석기가 준비되지 않았습니다. 설치 상태를 확인해 주세요."],
            coverage={"eligible_count": 0, "returned_count": 0, "work_ids": []},
        )

    candidates = {}
    for word, meaning, kind, level, daily, difficulty in DEMO_EXPRESSIONS[request.language]:
        if level != request.difficulty or request.kind not in {"all", kind}:
            continue
        sense_id = SENSES[request.language][word][0][0]
        candidates[(word, sense_id)] = {
            "id": sense_id, "word": word, "meaning": ENGLISH_DEMO_MEANINGS[sense_id] if request.explanation_language == "en" else meaning, "kind": kind,
            "difficulty": level, "everyday_reason": daily, "difficulty_reason": difficulty,
            "evidence": [], "frequency": None,
        }

    # Only the selected work/asset is examined. No full-script search index is
    # built and a source's public visibility never stands in for permission.
    ordered = {}
    checked = []
    issues = []
    lines = get_demo_lines()
    for work in works:
        allowed_assets = [asset for asset in work.get("assets", [])
                          if asset.get("language") == request.language
                          and asset.get("kind") == "demo"
                          and permitted(asset.get("rights", {}), "auto_access")
                          and permitted(asset.get("rights", {}), "display_excerpt")]
        if not allowed_assets:
            issues.append(f"{work['title']}: 이용이 허가된 학습 언어 자료가 없습니다.")
            continue
        checked.append(work["id"])
        for line in lines:
            if line["work_id"] != work["id"] or line["language"] != request.language:
                continue
            key = (line["target_word"], line["sense_id"])
            candidate = candidates.get(key)
            if candidate is None or not match_word(line["quote"], candidate["word"], request.language):
                continue
            item = ordered.setdefault(key, candidate)
            if any(proof["example_id"] == line["id"] for proof in item["evidence"]):
                continue
            item["evidence"].append({
                "work_id": work["id"], "work_title": work["title"],
                "source_url": allowed_assets[0]["source_url"], "example_id": line["id"],
            })
    items = list(ordered.values())
    for item in items[:MAX_RECOMMENDATIONS]:
        item.update(vocabulary_evidence(item["word"], request.language, item["kind"]))
    return RecommendationResponse(
        **base, status="ready" if items else "empty" if checked else "blocked",
        items=items[:MAX_RECOMMENDATIONS],
        notice=DEMO_NOTE + ". 선택한 가상 작품의 직접 작성 문장에서 확인한 표현입니다.",
        issues=issues,
        coverage={"eligible_count": len(items), "returned_count": min(len(items), MAX_RECOMMENDATIONS), "work_ids": checked},
    )
