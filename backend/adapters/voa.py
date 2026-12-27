"""On-demand search of verified VOA Learning English conversations."""

from datetime import datetime, timezone
from hashlib import sha256
from functools import cache
import json
from threading import Lock
import time
from urllib.robotparser import RobotFileParser

import httpx

from backend.adapters.providers import ProviderUnavailable
from backend.adapters.reviewed import Cue, Expression, MatchedLine, ReviewedSource, match_expression
from backend.adapters.voa_page import DATA, LESSONS, LESSON_URLS, ORIGIN, SERIES, UNVERIFIED, digest, parse_page
from backend.adapters.voa_review import CUES, EXPRESSIONS
from backend.domain.voa_match import excerpt, find_match

WORK_ID = "voa:lets-learn-english-level-1"
LEVEL2_WORK_ID = "voa:lets-learn-english-level-2"
LEVELS = {WORK_ID: 1, LEVEL2_WORK_ID: 2}
SOURCE_ID = "voa-learning-english"
DIRECTORY = ORIGIN + "/p/5644.html"
DIRECTORIES = {WORK_ID: DIRECTORY, LEVEL2_WORK_ID: ORIGIN + "/p/6765.html"}
URL = LESSONS[1]["url"]
ROBOTS = ORIGIN + "/robots.txt"
USER_AGENT = "DramaLogue/0.1 (+https://github.com/hj7321/DramaLogue)"
RULES_DIGEST = "f4a689e00b99ee3b49f8665b1390e3da7b6cc2d3dc97b9c8a3d54b7f6bdd4a37"
# Includes the surrounding turns used as context, even when they are not displayed.
CONVERSATION_DIGEST = "0c827c7e9f0eff4dbc7e3b066e5a9b471f1a8fcf6e11231e09a6ee2433881a5b"
SCOPE = "VOA Level {level}에서 선택한 회차의 공식 대화문 전체를 검색합니다. 시범 연동 중에는 단어와 뜻, 출처만 저장합니다."
POLICY_CHANGED = "VOA의 자동 접근 정책을 다시 확인해야 합니다. 공식 원문 링크를 이용해 주세요."


@cache
def _review(episode: int, level: int):
    """Load only our annotations and fingerprints. Source sentences stay out of the catalogue."""
    folder = "voa" if level == 1 else "voa-level2"
    record = json.loads((DATA / folder / f"{episode:02}.json").read_text("utf-8"))
    if record["episode"] != episode or not record["cues"]:
        raise ProviderUnavailable(UNVERIFIED)
    cues = []
    groups = {}
    for item in record["cues"]:
        frame = f"l{episode}-{item['row']:02}"
        cues.append(Cue(frame, item["digest"], item["translation"], item["context"]))
        for word, meaning, level, *aliases in item["terms"]:
            meanings, difficulty, frames = groups.setdefault(word, ([], level, []))
            if meanings and (meanings[0] != meaning or difficulty != level):
                raise ProviderUnavailable(UNVERIFIED)
            meanings.extend([meaning, *aliases])
            frames.append(frame)
    expressions = tuple(
        Expression(word, tuple(dict.fromkeys(meanings)), (), tuple(frames), level,
                   "VOA 생활 영어 대화에서 쓰인 표현이에요.",
                   {"low": "익숙한 일상 상황에서 바로 쓰는 기본 표현이에요.",
                    "medium": "단어의 조합과 문맥을 함께 살펴보세요.",
                    "high": "문자 그대로의 뜻과 실제 쓰임을 구분해 보세요."}[level])
        for word, (meanings, level, frames) in groups.items()
    )
    return record["heading"], record["digest"], tuple(cues), expressions


def inventory(episode: int, level: int = 1):
    if level == 1 and episode == 1:
        return "Lesson 1: Welcome!", CONVERSATION_DIGEST, CUES, EXPRESSIONS
    return _review(episode, level)


def scope_counts(level: int = 1) -> dict[str, int]:
    lines, words, phrases = 0, set(), set()
    for episode in SERIES[level]:
        _, _, cues, expressions = inventory(episode, level)
        lines += len(cues)
        for item in expressions:
            (words if item.kind == "word" else phrases).add(item.word)
    return {"lines": lines, "words": len(words), "idioms": len(phrases)}


def assets(rights: dict, work_id: str = WORK_ID) -> list[dict]:
    level = LEVELS[work_id]
    rows = []
    for number, lesson in SERIES[level].items():
        terms = inventory(number, level)[3]
        sample = next((term for term in terms if term.level == "low" and term.kind == "word"), terms[0])
        rows.append({
            "id": f"voa-l{level}-{number:02}-en", "work_id": work_id, "source_id": SOURCE_ID,
            "language": "en", "kind": "transcript", "edition": f"VOA Learning English · Level {level}",
            "episode": number, "episode_title": lesson["title"], "source_url": lesson["url"],
            "has_timecodes": False, "accuracy": "공식 대화문 전체 검색 · 영상 대조 미확인",
            "sample_word": sample.word, "sample_meaning": sample.meanings[0], "rights": rights,
        })
    return rows


def source(episode: int = 1, *, work_id: str = WORK_ID) -> ReviewedSource:
    level = LEVELS[work_id]
    lesson = SERIES[level][episode]
    heading, _, cues, expressions = inventory(episode, level)
    # Keep the original identifiers in existing Level 1 notebooks.
    key = ("voa" if episode == 1 else f"voa-{episode}") if level == 1 else f"voa-l2-{episode}"
    return VoaSource(
        key=key, work_id=work_id, source_id=SOURCE_ID,
        name="VOA Learning English · learningenglish.voanews.com", link_title=f"VOA Level {level} · {heading}",
        url=lesson["url"], scope=SCOPE.format(level=level), meaning_license="DramaLogue · MIT",
        meaning_license_url="https://github.com/hj7321/DramaLogue/blob/main/LICENSE",
        cues=cues, expressions=expressions, transcript=transcript if level == episode == 1 else _reader(episode, level),
        episode=episode, episode_title=lesson["title"],
    )


def _fetch(url: str) -> str:
    if url != ROBOTS and url not in LESSON_URLS:
        raise ProviderUnavailable(UNVERIFIED)
    mime, limit = ("text/plain", 64 * 1024) if url == ROBOTS else ("text/html", 1024 * 1024)
    try:
        with httpx.stream("GET", url, headers={"User-Agent": USER_AGENT}, timeout=10,
                          follow_redirects=False) as response:
            if response.status_code != 200 or response.headers.get("content-type", "").split(";")[0].lower() != mime:
                raise ProviderUnavailable(UNVERIFIED)
            data = bytearray()
            for chunk in response.iter_bytes(chunk_size=16384):
                if len(data) + len(chunk) > limit:
                    raise ProviderUnavailable(UNVERIFIED)
                data.extend(chunk)
            return data.decode("utf-8-sig")
    except (httpx.HTTPError, UnicodeError) as exc:
        raise ProviderUnavailable(UNVERIFIED) from exc


def check_robots(text: str) -> None:
    rules = [line.split("#")[0].strip() for line in text.splitlines()]
    digest = sha256("\n".join(line for line in rules if line).encode()).hexdigest()
    policy = RobotFileParser()
    policy.parse(rules)
    if digest != RULES_DIGEST or not all(policy.can_fetch(USER_AGENT, url) for url in LESSON_URLS):
        raise ProviderUnavailable(POLICY_CHANGED)


def verify_conversation(html: str, episode: int, level: int) -> tuple[dict[str, str], dict[str, str]]:
    parser = parse_page(html, episode, level)
    heading, expected, cues, _ = inventory(episode, level)
    if parser.titles != [heading] or digest("\n".join(parser.rows)) != expected:
        raise ProviderUnavailable(UNVERIFIED)
    lines = {}
    for cue in cues:
        number = int(cue.frame.split("-")[1])
        if not 1 <= number <= len(parser.rows):
            raise ProviderUnavailable(UNVERIFIED)
        row = parser.rows[number - 1]
        if digest(row) != cue.digest or parser.dialogue.get(number) != row.partition(": ")[2]:
            raise ProviderUnavailable(UNVERIFIED)
        lines[cue.frame] = parser.dialogue[number]
    dialogue = {f"l{episode}-{number:02}": text for number, text in parser.dialogue.items()}
    return lines, dialogue


def verify_cues(html: str, episode: int = 1, level: int = 1) -> dict[str, str]:
    return verify_conversation(html, episode, level)[0]


def match_dialogue(dialogue: dict[str, str], cues: tuple[Cue, ...], word: str,
                   item: Expression | None, limit: int) -> list[MatchedLine]:
    """Search every turn. Only link a reviewed sense to its precise annotated frames."""
    annotations = {cue.frame: cue for cue in cues}
    results = []
    for frame, text in dialogue.items():
        reviewed = match_expression(item, text, word) if item and frame in item.frames else None
        match = reviewed or find_match(text, word)
        if not match:
            continue
        clipped = excerpt(text, match, limit)
        if not clipped:
            continue
        quote, highlight = clipped
        annotation = annotations.get(frame) if quote == text else None
        results.append(MatchedLine(frame, quote, highlight, bool(reviewed), annotation))
    results.sort(key=lambda line: (not line.sense_verified, line.match.match_type != "exact"))
    unique = {}
    for result in results:
        unique.setdefault(result.text, result)
        if len(unique) == 5:
            break
    return list(unique.values())


class AccessGate:
    """Share the robots review and space page requests across lessons in this process."""

    def __init__(self):
        self.lock = Lock()
        self.robots_until = self.next_request = 0

    def fetch(self, url: str) -> str:
        with self.lock:
            wait = self.next_request - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self.next_request = time.monotonic() + 2
            if time.monotonic() >= self.robots_until:
                check_robots(_fetch(ROBOTS))
                self.robots_until = time.monotonic() + 3600
            return _fetch(url)


class OfficialLesson:
    """Keep only recommendation cues and up to five hits for the most recent lookup."""

    def __init__(self, episode: int = 1, gate: AccessGate | None = None, *, level: int = 1):
        self.level = level
        self.episode = episode
        self.gate = gate or AccessGate()
        self._lock = Lock()
        self._next_try = self._valid_until = 0
        self._verified = None
        self._last_search = None

    def _refresh(self) -> dict[str, str]:
        # The calling thread holds the lesson lock. Drop old hits before any
        # verification attempt so failures never fall back to stale content.
        self._verified = self._last_search = None
        now = time.monotonic()
        if now < self._next_try:
            raise ProviderUnavailable(UNVERIFIED)
        self._next_try = now + 2
        html = self.gate.fetch(SERIES[self.level][self.episode]["url"])
        lines, dialogue = verify_conversation(html, self.episode, self.level)
        self._verified = lines, datetime.now(timezone.utc).isoformat()
        self._valid_until = min(time.monotonic() + 60, self.gate.robots_until)
        self._next_try = 0  # Successful calls are already spaced by AccessGate.
        return dialogue

    def read(self) -> tuple[dict[str, str], str]:
        with self._lock:
            if not self._verified or time.monotonic() >= self._valid_until:
                self._refresh()
            return self._verified

    def lookup(self, word: str, item: Expression | None, limit: int) -> tuple[list[MatchedLine], str]:
        # No learner definition, raw query, HTML or complete script in the cache.
        key = (digest(word), item, limit)
        with self._lock:
            if self._last_search and self._last_search[0] == key and time.monotonic() < self._valid_until:
                return self._last_search[1], self._verified[1]
            dialogue = self._refresh()
            cues = inventory(self.episode, self.level)[2]
            hits = match_dialogue(dialogue, cues, word, item, limit)
            self._last_search = key, hits
            return hits, self._verified[1]


class VoaSource(ReviewedSource):
    transcript: OfficialLesson

    def _matched_lines(self, word: str, item: Expression | None, sense_matches: bool,
                       limit: int) -> tuple[list[MatchedLine], str]:
        return self.transcript.lookup(word, item if sense_matches else None, limit)


_gate = AccessGate()


@cache
def _reader(episode: int, level: int) -> OfficialLesson:
    return OfficialLesson(episode, _gate, level=level)


transcript = _reader(1, 1)
