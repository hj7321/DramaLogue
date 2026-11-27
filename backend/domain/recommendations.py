"""Work-bound recommendations from rights-cleared, sense-reviewed evidence only.

Frequency alone cannot distinguish everyday usage from specialist senses. The
initial provider therefore uses an editorial allowlist and verifies every item
against the selected fictional source. Real transcripts are not connected.
"""

from backend.adapters.vocabulary import CEFR_URL, FREQUENCY_URL, vocabulary_evidence
from backend.domain.analyzers import analyzer_status, match_word
from backend.domain.demo import DEMO_EXPRESSIONS, DEMO_NOTE, SENSES, get_demo_lines
from backend.domain.rights import permitted
from backend.domain.search import InvalidSelection
from backend.models import RecommendationRequest, RecommendationResponse

MAX_RECOMMENDATIONS = 24
METHOD = {
    "label": "DramaLogue 일상 표현 선정 · 자체 난이도",
    "description": "생활 속 사용 장면과 뜻을 검토한 표현만 고릅니다. 난이도는 친숙도·추상성·관용적 의미를 기준으로 직접 분류했으며 CEFR·JLPT·TOPIK 공식 등급이 아닙니다. 빈도만으로 난이도나 일상성을 판정하지 않습니다.",
    "source_urls": ["/api/demo/rights", CEFR_URL, FREQUENCY_URL],
}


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
        return RecommendationResponse(
            **base, status="blocked", items=[],
            notice="이 작품에 등장하는 표현은 아직 확인할 수 없어요.",
            issues=["이용이 허가된 대사 자료가 연결되지 않아 작품별 단어·숙어를 추출하지 않았습니다. 일반 어휘를 이 작품에 나온 표현처럼 추천하지 않습니다."],
            coverage={"eligible_count": 0, "returned_count": 0, "work_ids": []},
        )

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
            "id": sense_id, "word": word, "meaning": meaning, "kind": kind,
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
