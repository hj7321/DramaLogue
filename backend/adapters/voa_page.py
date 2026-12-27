"""Parse VOA's official lesson page without retaining page or player content."""

from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re

from backend.adapters.providers import ProviderUnavailable

DATA = Path(__file__).resolve().parents[2] / "data"
ORIGIN = "https://learningenglish.voanews.com"


def _directory(filename: str, count: int) -> dict[int, dict]:
    rows = json.loads((DATA / filename).read_text("utf-8"))
    if [row["episode"] for row in rows] != list(range(1, count + 1)) or any(
        not re.fullmatch(r"https://learningenglish\.voanews\.com/a/[a-z0-9-]+/\d+\.html", item["url"])
        for item in rows
    ):
        raise ValueError(f"Invalid VOA lesson directory: {filename}")
    return {row["episode"]: row for row in rows}


LESSONS = _directory("voa-lessons.json", 52)
SERIES = {1: LESSONS, 2: _directory("voa-level2-lessons.json", 30)}
LESSON_URLS = frozenset(row["url"] for lessons in SERIES.values() for row in lessons.values())
if len(LESSON_URLS) != sum(map(len, SERIES.values())):
    raise ValueError("VOA lessons must have distinct URLs across both levels")

UNVERIFIED = "VOA의 회차와 대화문을 검증하지 못했습니다. 공식 원문 링크를 확인해 주세요."


def digest(value: str) -> str:
    return sha256(value.encode()).hexdigest()


class LessonParser(HTMLParser):
    """Accept named turns in the Conversation section, including inline emphasis."""

    def __init__(self):
        super().__init__()
        self.canonical = []
        self.titles = []
        self.sections = 0
        self.active = False
        self.rows = []
        self.tag = None
        self.fragments = []
        self.headings = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "link" and attributes.get("rel") == "canonical":
            self.canonical.append(attributes.get("href"))
        if tag in ("h1", "h2", "h3", "h4") or (self.active and tag in ("div", "p") and not attrs):
            self.tag = tag
            self.fragments = []
        elif tag == "br" and self.tag in ("div", "p"):
            self.fragments.append("\n")
        elif tag in ("div", "p", "script", "style", "template"):
            self.tag = None

    def handle_data(self, data):
        if self.tag:
            self.fragments.append(data)

    def handle_endtag(self, tag):
        if tag != self.tag:
            return
        self.tag = None
        value = "".join(self.fragments).replace("\u200b", "").replace("\ufeff", "")
        clean = " ".join(value.split())
        if tag == "h1":
            self.titles.append(clean)
        elif tag in ("h2", "h3", "h4"):
            self.headings.append(clean)
            self.active = clean.strip(": ").casefold() == "conversation"
            if self.active:
                self.sections += 1
        elif self.active:
            for line in value.splitlines():
                speaker, _, text = line.partition(":")
                if text.strip() and re.fullmatch(r"[A-Za-z][A-Za-z0-9 .’'&-]{0,29}", speaker.strip()):
                    self.rows.append(speaker.strip() + ": " + " ".join(text.split()))


def parse_page(html: str, episode: int, level: int = 1) -> LessonParser:
    parser = LessonParser()
    parser.feed(html)
    parser.close()
    if (parser.canonical != [SERIES[level][episode]["url"]] or len(parser.titles) != 1
            or not re.match(rf"Lesson\s+{episode}\b", parser.titles[0], re.I)
            or parser.sections != 1 or not parser.rows):
        raise ProviderUnavailable(UNVERIFIED)
    return parser
