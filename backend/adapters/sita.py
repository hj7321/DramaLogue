"""Verify a curated set of spoken English cues from the official transcript."""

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
from backend.adapters.reviewed import ReviewedSource
from backend.adapters.sita_review import CUES, EXPRESSIONS

WORK_ID = "wd:Q739285"
SOURCE_ID = "sita-official"
ORIGIN = "https://www.sitasingstheblues.com"
URL = ORIGIN + "/transcript/Sita_transcription.txt"
LICENSE = "https://creativecommons.org/licenses/by-sa/3.0/"
USER_AGENT = "DramaLogue/0.1 (+https://github.com/hj7321/DramaLogue)"
SCOPE = "공식 전사에서 검토한 단어와 숙어만 검색합니다. 추천 목록에서 지원하는 뜻을 확인하세요."
COOLDOWN = 10
RECHECK_INTERVAL_SECONDS = 60 * 60
REVIEW_BYTES = 6400


def _rate_store() -> tuple[str, str] | None:
    """Resolve one complete REST credential pair. Only local development can use SQLite."""
    hosted = os.getenv("VERCEL") == "1"
    pairs = [("SITA_RATE_REDIS_URL", "SITA_RATE_REDIS_TOKEN")]
    if hosted:
        pairs.extend([
            ("KV_REST_API_URL", "KV_REST_API_TOKEN"),
            ("UPSTASH_REDIS_REST_URL", "UPSTASH_REDIS_REST_TOKEN"),
        ])
    for url_key, token_key in pairs:
        url, token = os.getenv(url_key, "").strip(), os.getenv(token_key, "").strip()
        if not url and not token:
            continue
        try:
            endpoint = urlsplit(url)
            valid = endpoint.scheme == "https" and endpoint.hostname and endpoint.username is None
        except ValueError:
            valid = False
        if token and valid:
            return url, token
        # Never send a token from another integration to a partially configured URL.
        break
    else:
        if not hosted:
            return None
    raise ProviderUnavailable("서버 간 공식 사이트 요청 간격을 조율하는 저장소 연결이 필요합니다.")


def configured() -> bool:
    try:
        _rate_store()
    except ProviderUnavailable:
        return False
    return True


def _reserve_slot() -> bool:
    """Reserve a site-wide request slot before contacting the origin."""
    store = _rate_store()
    if store is not None:
        redis_url, token = store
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
                prefix = _fetch_prefix(URL, REVIEW_BYTES)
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


def source() -> ReviewedSource:
    return ReviewedSource(
        key="sita", work_id=WORK_ID, source_id=SOURCE_ID,
        name="Nina Paley · Sita Sings the Blues 공식 전사", link_title="Sita Sings the Blues · 공식 영어 전사",
        url=URL, scope=SCOPE, meaning_license="CC BY-SA 3.0", meaning_license_url=LICENSE,
        cues=CUES, expressions=EXPRESSIONS, transcript=transcript, configured=configured(),
    )
