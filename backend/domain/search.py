"""On-demand orchestration with distinct rights, source, and meaning checks."""

from datetime import datetime, timezone

from backend.adapters.dictionaries import demo_sense_id
from backend.adapters.transcripts import reviewed_sources
from backend.adapters.providers import ProviderUnavailable
from backend.domain.analyzers import analyzer_status, match_word
from backend.domain.demo import DEMO_NOTE, DEMO_RIGHTS, ENGLISH_DEMO_CONTEXTS, get_demo_lines, get_demo_works
from backend.domain.rights import permitted, supplement_notice
from backend.models import Example, Rights, SearchRequest, SearchResult, SourceLink


class InvalidSelection(ValueError):
    pass


def _example(line: dict, work: dict | None, term, matched, explanation_language: str) -> Example:
    return Example(
        id=line["id"],
        work_id=line["work_id"],
        work_title=work["title"] if work else "직접 쓴 보완 연습 문장 (데모)",
        original_title=work["original_title"] if work else None,
        media_type=work["media_type"] if work else "other",
        countries=work["countries"] if work else [],
        year=None,
        season=None,
        episode=None,
        episode_title=None,
        language=line["language"],
        kind="demo",
        quote=line["quote"],
        segments=matched.segments(line["quote"]),
        match_type=matched.match_type,
        meaning=term.meaning,
        explanation=line["explanation"],
        context=ENGLISH_DEMO_CONTEXTS.get(line["context"]) if explanation_language == "en" else line["context"],
        source_id="dramalogue-demo",
        source_name="DramaLogue 직접 작성 · " + DEMO_NOTE,
        source_url=f"/api/demo/{line['work_id']}" if work else "/api/demo/supplements",
        verified_at=datetime.now(timezone.utc).isoformat(),
        verification="demo",
        supplement_type=line["supplement_type"],
        rights=Rights.model_validate(DEMO_RIGHTS),
    )


def _validate_works(request: SearchRequest, get_work) -> list[dict]:
    works = []
    for identifier in request.work_ids:
        work = get_work(identifier, request.mode)
        if work is None:
            raise InvalidSelection("선택한 작품이 현재 모드의 카탈로그에 없습니다.")
        if bool(work.get("is_demo")) != (request.mode == "demo"):
            raise InvalidSelection("실제 작품과 데모 작품을 같은 검색에 섞을 수 없습니다.")
        language = work.get("original_language")
        if (language is not None and language != request.language) or (language is None and request.language not in work.get("text_languages", [])):
            raise InvalidSelection("선택한 작품의 확인된 언어가 학습 언어와 맞지 않습니다.")
        works.append(work)
    return works


def search(request: SearchRequest, *, get_work, sources: list[dict] | None = None) -> SearchResult:
    works = _validate_works(request, get_work)
    base = {
        "term_id": request.term.id,
        "word": request.term.word,
        "meaning": request.term.meaning,
        "meaning_source": request.term.meaning_source,
        "is_demo": request.mode == "demo",
    }
    if request.mode == "real":
        policies = {source["id"]: source.get("rights", {}) for source in (sources or [])}
        links = []
        examples = []
        searched = []
        issues = []
        source_error = False
        providers = reviewed_sources(request.voa_episode, request.voa_level2_episode)
        for work in works:
            source = providers.get(work["id"])
            asset = source.asset_for(work) if source else None
            if source and asset and request.language == "en":
                policy = policies.get(source.source_id, {})
                links.append(SourceLink(title=source.link_title, url=source.url,
                                        reason=source.scope, retain_url=permitted(policy, "retain_url")))
                if not all(permitted(policy, key) and permitted(asset["rights"], key)
                           for key in ("auto_access", "display_excerpt", "translate")):
                    issues.append("공식 전사의 접근·표시·번역 권한 확인이 필요합니다.")
                    continue
                if not source.configured:
                    issues.append("이 서버는 공식 사이트의 요청 간격을 조율하는 연결이 필요합니다. 전사 원문 링크를 이용해 주세요.")
                    continue
                try:
                    examples.extend(source.find_examples(work, request.term, Rights.model_validate(policy)))
                    searched.append(work["id"])
                    issues.append(source.scope)
                except ProviderUnavailable as exc:
                    source_error = True
                    issues.append(str(exc))
                continue
            # Curated index links establish where to visit, never that dialogue was
            # verified or that automated access/republication has been licensed.
            for source_link in work.get("source_links", []):
                links.append(SourceLink(
                    title=f"{work['title']} · {source_link['title']}",
                    url=source_link["url"],
                    reason=source_link["note"],
                    retain_url=permitted(policies.get(source_link["source_id"], {}), "retain_url"),
                ))
            if work.get("source_url"):
                links.append(SourceLink(
                    title=work["title"],
                    url=work["source_url"],
                    reason="작품 메타데이터 출처입니다. 대사 원문 접근·앱 재사용 권한은 확보되지 않았습니다.",
                    retain_url=permitted(policies.get(work["source_id"], {}), "retain_url"),
                ))
        if searched:
            if len(searched) < len(works):
                status = "partial"
                issues.append("일부 선택 작품은 검색 가능한 대사 출처가 없어 출처 링크만 제공합니다.")
            else:
                status = "complete" if examples else "no_results"
        elif source_error:
            status = "error"
        else:
            status = "blocked"
            issues.append("선택한 작품에 이용 가능한 대사 출처가 없습니다. 대사 존재 여부를 확인하지 못했습니다.")
        # Stable across the selected works. A common word in an earlier lesson
        # must not crowd reviewed senses from a later lesson out of the five slots.
        examples.sort(key=lambda example: not example.sense_verified)
        return SearchResult(**base, status=status, links=links, issues=issues,
                            selected_examples=examples[:5], searched_work_ids=searched)

    if request.language in {"ja", "ko"} and analyzer_status(request.language) != "ready":
        return SearchResult(**base, status="error", issues=["형태소 분석기가 준비되지 않아 정확한 단어 경계를 검증하지 못했습니다. 설치 상태를 확인해 주세요."], searched_work_ids=[])

    sense_id = demo_sense_id(request.language, request.term.word, request.term.meaning)
    if sense_id is None:
        return SearchResult(**base, status="no_results", issues=["이 단어·뜻 조합은 직접 작성한 데모 문장에 없습니다. 실제 작품에서 찾지 못했다는 의미가 아닙니다."], searched_work_ids=request.work_ids)

    all_lines = get_demo_lines()
    selected = []
    seen = set()
    for work in works:
        candidates = []
        for line in all_lines:
            if line["work_id"] != work["id"] or line["sense_id"] != sense_id or line["language"] != request.language:
                continue
            matched = match_word(line["quote"], request.term.word, request.language)
            if matched is None:
                continue
            example = _example(line, work, request.term, matched, request.explanation_language)
            if example.id not in seen:
                candidates.append(example)
                seen.add(example.id)
        candidates.sort(key=lambda example: example.match_type != "exact")
        selected.extend(candidates)
        if len(selected) >= 5:
            break
    selected = selected[:5]
    supplements = []
    if not selected:
        for line in all_lines:
            if line["work_id"] is not None or line["sense_id"] != sense_id or line["language"] != request.language:
                continue
            matched = match_word(line["quote"], request.term.word, request.language)
            if matched:
                supplements.append(_example(line, None, request.term, matched, request.explanation_language))
            if len(supplements) == 3:
                break
    issues = [DEMO_NOTE + ". 선택한 가상 작품의 직접 작성 문장만 검색했습니다."]
    if request.language == "en" and analyzer_status("en") != "ready":
        issues.append("영어 활용형 분석기가 연결되지 않아 정확한 표면형만 검색했습니다.")
    return SearchResult(
        **base,
        status="complete" if selected or supplements else "no_results",
        selected_examples=selected,
        supplement_examples=supplements,
        supplement_notice=supplement_notice([example.supplement_type for example in supplements if example.supplement_type]),
        issues=issues,
        searched_work_ids=request.work_ids,
    )


def demo_source(work_id: str) -> dict | None:
    if work_id == "rights":
        return {"notice": DEMO_NOTE, "rights": DEMO_RIGHTS}
    if work_id == "supplements":
        return {"notice": DEMO_NOTE, "source": "DramaLogue 직접 쓴 보완 연습 문장", "lines": [line for line in get_demo_lines() if line["work_id"] is None]}
    work = next((item for item in get_demo_works() if item["id"] == work_id), None)
    if work is None:
        return None
    return {"notice": DEMO_NOTE, "work": work, "lines": [line for line in get_demo_lines() if line["work_id"] == work_id]}
