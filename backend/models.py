"""Validated public API contracts; JSON uses snake_case throughout."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StringConstraints, model_validator

Language = Literal["en", "ja", "ko"]
Mode = Literal["real", "demo"]
Word = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Meaning = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class ApiModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Rights(ApiModel):
    auto_access: bool = False
    display_excerpt: bool = False
    translate: bool = False
    send_to_llm: bool = False
    persist_text: bool = False
    retain_url: bool = False
    export_text: bool = False
    expires_at: str | None = None
    evidence_url: str | None = None
    note: str = "권리가 확인되지 않았습니다."


class TextAsset(ApiModel):
    id: str
    work_id: str
    source_id: str
    language: str | None
    kind: Literal["screenplay", "transcript", "subtitle", "translated_subtitle", "dub", "demo"]
    season: int | None = None
    episode: int | None = None
    episode_title: str | None = None
    sample_word: str | None = None
    sample_meaning: str | None = None
    edition: str | None = None
    has_timecodes: bool = False
    accuracy: str
    source_url: str
    rights: Rights


class SourceIndexLink(ApiModel):
    """A manually reviewed index link does not grant access to its dialogue."""

    source_id: str
    title: str
    url: str
    note: str
    checked_at: str | None = None


class WorkImage(ApiModel):
    url: str
    source_url: str
    license_name: str
    license_url: str
    attribution: str
    kind: Literal["representative_image"]
    checked_at: str
    filename: str
    evidence_url: str
    role: Literal["poster", "still", "title_card", "key_art"]
    role_evidence: str
    role_evidence_url: str


class Work(ApiModel):
    id: str
    imdb_id: str | None = Field(default=None, pattern=r"^tt[0-9]{7,10}$")
    title: str
    original_title: str | None = None
    aliases: list[str] = Field(default_factory=list)
    media_type: Literal["live_action_series", "tv_series", "anime_series", "educational_series", "film", "other"]
    countries: list[str] = Field(default_factory=list)
    original_language: Language | None = None
    text_languages: list[str] = Field(default_factory=list)
    year: int | None = None
    source_id: str
    source_url: str
    status: Literal["metadata_only", "text_listed", "original_verified", "rights_blocked", "demo"]
    verified_episode_count: int | None = None
    declared_episode_count: int | None = None
    is_demo: bool = False
    provenance: dict[str, str] = Field(default_factory=dict)
    assets: list[TextAsset] = Field(default_factory=list)
    source_links: list[SourceIndexLink] = Field(default_factory=list)
    image: WorkImage | None = None


class CatalogDiscoveryRequest(ApiModel):
    q: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    language: Language


class Season(ApiModel):
    """Metadata identity, separate from whether any dialogue was verified."""

    id: str
    work_id: str
    number: int | None = None
    title: str | None = None
    source_url: str
    declared_episode_count: int | None = None
    verified_episode_count: int | None = None


class Episode(ApiModel):
    id: str
    work_id: str
    season_id: str | None = None
    number: int | None = None
    title: str | None = None
    source_url: str
    verified_languages: list[str] = Field(default_factory=list)


class MeaningSource(ApiModel):
    kind: Literal["dictionary", "reviewed"] = "dictionary"
    source: Annotated[str, StringConstraints(max_length=300)]
    source_url: Annotated[str, StringConstraints(max_length=2000)]
    license: Annotated[str, StringConstraints(max_length=200)]
    license_url: Annotated[str, StringConstraints(max_length=2000)]
    original_definition: Meaning
    modified: bool = False
    lemma: Annotated[str, StringConstraints(max_length=80)] | None = None


class ConfirmedTerm(ApiModel):
    id: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    word: Word
    meaning: Meaning
    confirmed: StrictBool
    meaning_source: MeaningSource | None = None

    @model_validator(mode="after")
    def meaning_must_be_confirmed(self):
        if not self.confirmed:
            raise ValueError("단어의 뜻을 먼저 확인해 주세요.")
        if self.meaning_source:
            self.meaning_source.modified = self.meaning != self.meaning_source.original_definition
        return self


class LearningRequest(ApiModel):
    voa_episode: int = Field(default=1, ge=1, le=52, strict=True)
    voa_level2_episode: int = Field(default=1, ge=1, le=30, strict=True)
    mode: Mode = "real"
    language: Language
    explanation_language: Literal["ko", "en"] = "ko"

    @model_validator(mode="after")
    def supported_explanation(self):
        if self.mode == "real" and self.explanation_language != "ko":
            raise ValueError("Real dictionary definitions are currently available in Korean.")
        return self


class SearchRequest(LearningRequest):
    work_ids: Annotated[list[str], Field(min_length=1, max_length=20)]
    term: ConfirmedTerm

    @model_validator(mode="after")
    def unique_work_ids(self):
        if len(set(self.work_ids)) != len(self.work_ids):
            raise ValueError("선택 작품이 중복되었습니다.")
        if any(not identifier or len(identifier) > 100 for identifier in self.work_ids):
            raise ValueError("작품 식별자가 올바르지 않습니다.")
        return self


class MeaningRequest(LearningRequest):
    words: Annotated[list[Word], Field(min_length=1, max_length=10)]
    work_ids: list[Annotated[str, StringConstraints(min_length=1, max_length=100)]] = Field(
        default_factory=list, max_length=20
    )


Difficulty = Literal["low", "medium", "high"]


class RecommendationRequest(LearningRequest):
    work_ids: Annotated[list[Annotated[str, StringConstraints(min_length=1, max_length=100)]], Field(min_length=1, max_length=20)]
    difficulty: Difficulty = "low"
    kind: Literal["all", "word", "idiom"] = "all"

    @model_validator(mode="after")
    def unique_work_ids(self):
        if len(set(self.work_ids)) != len(self.work_ids):
            raise ValueError("선택 작품이 중복되었습니다.")
        return self


class ExpressionEvidence(ApiModel):
    work_id: str
    work_title: str
    source_url: str
    example_id: str


class ExpressionFrequency(ApiModel):
    zipf: float
    source_url: str


class CefrEntry(ApiModel):
    level: str
    pos: str


class ExpressionReference(ApiModel):
    cefr_levels: list[str] = Field(default_factory=list)
    cefr_entries: list[CefrEntry] = Field(default_factory=list)
    cefr_source_url: str | None = None
    cefr_note: str | None = None


class RecommendedExpression(ApiModel):
    id: str
    dictionary_candidate_id: str | None = None
    word: str
    meaning: str
    kind: Literal["word", "idiom"]
    difficulty: Difficulty
    everyday_reason: str
    difficulty_reason: str
    evidence: list[ExpressionEvidence]
    frequency: ExpressionFrequency | None = None
    reference: ExpressionReference | None = None


class RecommendationCoverage(ApiModel):
    eligible_count: int
    returned_count: int
    work_ids: list[str]


class RecommendationMethod(ApiModel):
    label: str
    description: str
    source_urls: list[str]


class RecommendationResponse(ApiModel):
    status: Literal["ready", "blocked", "empty"]
    items: list[RecommendedExpression]
    is_demo: bool
    notice: str
    issues: list[str]
    coverage: RecommendationCoverage
    method: RecommendationMethod


class Segment(ApiModel):
    text: str
    match: bool


class Example(ApiModel):
    id: str
    work_id: str | None
    work_title: str
    original_title: str | None = None
    media_type: str
    countries: list[str] = Field(default_factory=list)
    year: int | None = None
    season: int | None = None
    episode: int | None = None
    episode_title: str | None = None
    language: Language
    kind: str
    quote: str
    segments: list[Segment]
    match_type: Literal["exact", "inflected"]
    # A first-party text match alone does not establish the learner's intended sense.
    sense_verified: bool = True
    meaning: str
    explanation: str
    context: str | None = None
    source_id: str
    source_name: str
    source_url: str
    verified_at: str
    verification: Literal["demo", "source_verified"]
    supplement_type: str | None = None
    rights: Rights
    retention_notice: str | None = None


class SourceLink(ApiModel):
    title: str
    url: str
    reason: str
    retain_url: bool = False


class SearchResult(ApiModel):
    term_id: str
    word: str
    meaning: str
    meaning_source: MeaningSource | None = None
    status: Literal["complete", "no_results", "blocked", "partial", "error"]
    selected_examples: list[Example] = Field(default_factory=list)
    supplement_examples: list[Example] = Field(default_factory=list)
    supplement_notice: str | None = None
    links: list[SourceLink] = Field(default_factory=list)
    issues: list[str] = Field(default_factory=list)
    searched_work_ids: list[str] = Field(default_factory=list)
    is_demo: bool = False
