"""Verify a small, reviewed set of spoken English cues from the official transcript."""

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import os
from pathlib import Path
import sqlite3
from threading import Lock
import time
from urllib.parse import urlsplit

import httpx

from backend.adapters.providers import ProviderUnavailable
from backend.domain.analyzers import match_word, normalize
from backend.domain.rights import permitted
from backend.models import Example, Rights

WORK_ID = "wd:Q739285"
SOURCE_ID = "sita-official"
ORIGIN = "https://www.sitasingstheblues.com"
URL = ORIGIN + "/transcript/Sita_transcription.txt"
LICENSE = "https://creativecommons.org/licenses/by-sa/3.0/"
USER_AGENT = "DramaLogue/0.1 (+https://github.com/hj7321/DramaLogue)"
SCOPE = "검토한 일반 대사 3줄에서 hire(고용하다), where(어디), remember(기억하다)를 검색합니다."
COOLDOWN = 10
RECHECK_INTERVAL_SECONDS = 60 * 60


@dataclass(frozen=True)
class Cue:
    frame: str
    digest: str
    word: str
    meanings: tuple[str, ...]
    translation: str
    context: str


def asset_for(work: dict) -> dict | None:
    if work["id"] != WORK_ID or work.get("original_language") != "en":
        return None
    return next((asset for asset in (work.get("assets") or [])
                 if asset.get("source_id") == SOURCE_ID and asset.get("source_url") == URL
                 and asset.get("language") == "en" and asset.get("kind") == "transcript"), None)


# Frame labels identify a specific edition; they are not playback positions.
# Each translation is by DramaLogue under CC BY-SA 3.0, as is the source TXT.
CUES = (
    Cue("01:06:45:08", "a1109034ba78fd9660e47dd61e8c3d8375796825f39a48f25219e6c34ff1dc4e",
        "hire", ("고용하다", "채용하다", "사람을 고용하다", "(특히 美) (사람을) 고용하다"),
        "릭이 날 고용하고 싶대! 지금 새 스튜디오에서 일하고 있대.",
        "화자가 릭의 채용 의사를 전하며 새 스튜디오를 언급하고, 뒤이어 그곳이 어디인지 묻는 말이 나옵니다."),
    Cue("01:06:50:16", "26dc5e5265eddbbce41e20d3fc0c594a8f2053f4e2ef1109a2327339a51f458d",
        "where", ("어디", "어디에", "어디에서", "(의문대명사) 어디"), "거기가 어디야?",
        "릭이 일하는 새 스튜디오 이야기가 나온 뒤, 그곳의 위치를 묻는 질문이 이어집니다."),
    Cue("01:07:03:06", "dc91badf97723da931b0e1f917f695358c826e676e748fc8dba2018a0f705dfb",
        "remember", ("기억하다", "상기하다", "(타) 기억하다, 상기하다"), "그게 몇 년이었는지 기억이 안 나…",
        "화자가 지난 일을 떠올리며 정확한 연도가 기억나지 않는다고 말합니다."),
)


def configured() -> bool:
    url = os.getenv("SITA_RATE_REDIS_URL", "")
    token = os.getenv("SITA_RATE_REDIS_TOKEN", "")
    if not url and not token:
        return os.getenv("VERCEL") != "1"
    return bool(token and url.startswith("https://"))


def _reserve_slot() -> bool:
    """Reserve a site-wide request slot before contacting the origin."""
    redis_url = os.getenv("SITA_RATE_REDIS_URL", "")
    token = os.getenv("SITA_RATE_REDIS_TOKEN", "")
    if redis_url or token or os.getenv("VERCEL") == "1":
        if not token or not redis_url or urlsplit(redis_url).scheme != "https":
            raise ProviderUnavailable("서버 간 공식 사이트 요청 간격을 조율하는 저장소 연결이 필요합니다.")
        response = httpx.post(redis_url, json=["SET", "dramalogue:sita:request", "1", "NX", "EX", COOLDOWN + 1],
                              headers={"Authorization": f"Bearer {token}"}, timeout=4, follow_redirects=False)
        response.raise_for_status()
        result = response.json()
        if not isinstance(result, dict) or "result" not in result or result["result"] not in (None, "OK"):
            raise ProviderUnavailable("공식 사이트 요청 간격을 확인하지 못했습니다.")
        return result["result"] == "OK"

    # The regular local server and dev server can share a workspace. Persist
    # the last reservation across processes and restarts, without storing text.
    cache = Path(__file__).resolve().parents[2] / ".cache"
    cache.mkdir(exist_ok=True)
    db = sqlite3.connect(cache / "sita-rate.sqlite3", timeout=2)
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS gate (id INTEGER PRIMARY KEY, next_at REAL NOT NULL)")
            now = time.time()
            row = db.execute("SELECT next_at FROM gate WHERE id = 1").fetchone()
            if row and now < row[0]:
                return False
            db.execute("INSERT OR REPLACE INTO gate VALUES (1, ?)", (now + COOLDOWN + 1,))
            return True
    finally:
        db.close()


def _fetch_prefix(url: str, limit: int) -> str:
    deadline = time.monotonic() + COOLDOWN + 2
    while not _reserve_slot():
        if time.monotonic() >= deadline:
            raise ProviderUnavailable("공식 사이트 요청 간격을 지키기 위해 잠시 후 다시 검색할 수 있습니다.")
        time.sleep(1)
    headers = {"User-Agent": USER_AGENT, "Accept-Encoding": "identity"}
    if url == URL:
        headers["Range"] = f"bytes=0-{limit - 1}"
    with httpx.stream("GET", url, headers=headers, timeout=8, follow_redirects=False) as response:
        if response.status_code not in (200, 206):
            raise ProviderUnavailable(f"공식 사이트가 HTTP {response.status_code}로 응답해 확인을 중단했습니다.")
        if response.headers.get("content-type", "").split(";")[0].strip() != "text/plain":
            raise ProviderUnavailable("공식 파일의 응답 형식이 달라졌습니다.")
        if response.status_code == 206 and (url != URL or not response.headers.get("content-range", "").startswith("bytes 0-")):
            raise ProviderUnavailable("공식 파일의 시작 범위를 확인하지 못했습니다.")
        data = bytearray()
        for chunk in response.iter_bytes(chunk_size=1024):
            data.extend(chunk[:limit - len(data)])
            if len(data) == limit:
                if url != URL:
                    raise ProviderUnavailable("공식 사이트의 접근 정책을 끝까지 확인할 수 없습니다.")
                break
    # A prefix can end inside a UTF-8 character. Only complete lines are used.
    return bytes(data).decode("utf-8-sig", errors="replace")


class OfficialTranscript:
    def __init__(self):
        self.lock = Lock()
        self.policy_until = 0.0
        self.excerpts_until = 0.0
        self.excerpts: dict[str, str] = {}
        self.checked_at = ""

    def remaining_cache_seconds(self) -> int:
        return max(0, int(min(self.excerpts_until, self.policy_until) - time.monotonic()))

    def read(self) -> tuple[dict[str, str], str]:
        with self.lock:
            now = time.monotonic()
            if now < min(self.excerpts_until, self.policy_until):
                return self.excerpts, self.checked_at
            try:
                if now >= self.policy_until:
                    robots = _fetch_prefix(ORIGIN + "/robots.txt", 16384)
                    rules = [line.partition("#")[0].strip().casefold() for line in robots.splitlines()]
                    # Only the policy actually reviewed for this pilot. A change
                    # requires review instead of silently assuming permission.
                    if [rule for rule in rules if rule] != ["user-agent: *", "crawl-delay: 10"]:
                        raise ProviderUnavailable("공식 사이트의 자동 접근 정책이 변경되어 재확인이 필요합니다.")
                    self.policy_until = time.monotonic() + RECHECK_INTERVAL_SECONDS
                prefix = _fetch_prefix(URL, 2048)
                self.excerpts = verify_cues(prefix)
            except (httpx.HTTPError, sqlite3.Error, OSError, ValueError) as exc:
                raise ProviderUnavailable("공식 전사를 확인할 수 없습니다. 잠시 후 다시 시도해 주세요.") from exc
            self.checked_at = datetime.now(timezone.utc).isoformat()
            self.excerpts_until = time.monotonic() + RECHECK_INTERVAL_SECONDS
            return self.excerpts, self.checked_at


def verify_cues(prefix: str) -> dict[str, str]:
    header = prefix.partition("01:")[0]
    if (not header.startswith('### Transcript for "Sita Sings the Blues" (see sitasingstheblues.com).')
            or "Creative Commons Attribution-ShareAlike 3.0 (CC-BY-SA) license;" not in header
            or "creativecommons.org/licenses/by-sa/3.0/" not in header):
        raise ProviderUnavailable("전사 제목 또는 라이선스 고지가 변경되었습니다.")
    approved = {cue.frame: cue.digest for cue in CUES}
    result = {}
    for line in prefix.split("\n")[:-1]:
        frame, _, text = line.rstrip("\r").partition("\t")
        if frame in approved:
            if frame in result or sha256(text.encode()).hexdigest() != approved[frame]:
                raise ProviderUnavailable("검토한 대사와 현재 공식 전사가 달라졌습니다.")
            result[frame] = text
    if result.keys() != approved.keys():
        raise ProviderUnavailable("공식 전사에서 검토한 구간을 모두 찾을 수 없습니다.")
    return result


transcript = OfficialTranscript()


def find_examples(work: dict, term, rights: Rights) -> list[Example]:
    if not all(permitted(rights, action) for action in ("auto_access", "display_excerpt", "translate")):
        raise ProviderUnavailable("이 자료의 접근·표시·번역 권한을 확인하지 못했습니다.")
    lines, checked_at = transcript.read()
    meaning = normalize(term.meaning).rstrip(".。").strip()
    try:
        limit = min(240, int(os.getenv("DRAMALOGUE_EXCERPT_MAX_CHARS") or "240"))
    except ValueError as exc:
        raise ProviderUnavailable("발췌 길이 설정을 확인해야 합니다.") from exc
    results = []
    for cue in CUES:
        if meaning not in {normalize(value) for value in cue.meanings} or not match_word(cue.word, term.word, "en"):
            continue
        text = lines[cue.frame]
        match = match_word(text, term.word, "en")
        if match and len(text) <= limit:
            results.append(Example(
                id=f"sita-en-{cue.frame}", work_id=WORK_ID, work_title=work["title"],
                original_title=work["original_title"], media_type="film", countries=work["countries"],
                year=work["year"], language="en", kind="transcript", quote=text, segments=match.segments(text),
                match_type=match.match_type, meaning=term.meaning, explanation=cue.translation, context=cue.context,
                source_id=SOURCE_ID, source_name="Nina Paley · Sita Sings the Blues 공식 전사",
                source_url=URL, verified_at=checked_at, verification="source_verified", rights=rights,
            ))
    return results
