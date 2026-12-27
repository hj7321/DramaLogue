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

# A few turns span multiple paragraphs or use a nonstandard speaker label. Each
# entry pins an unlabelled line's ordinal, preceding named row, prefix length
# (speaker label only), and hash of the full line before any text is removed.
CONTINUATIONS = json.loads((DATA / "voa-continuations.json").read_text("utf-8"))

# These colons introduce examples within Professor Bot's speech, not new speakers.
_INLINE_COLONS = {(2, 6, 26), (2, 12, 13), (2, 16, 12), (2, 16, 13), (2, 19, 10), (2, 20, 9)}
_PARENTHESES = re.compile(r"\([^()]*\)|\[[^\[\]]*\]")


def digest(value: str) -> str:
    return sha256(value.encode()).hexdigest()


def _spoken_parts(key: tuple[int, int, int], text: str) -> list[str]:
    """Preserve source spans on either side of a direction as separate excerpts."""
    # In Level 2, lesson 24, a colon introduces a song without a stage direction.
    if key == (2, 24, 25):
        text = text.partition(":")[0]
    text = re.split(r"\((?:sings?|singing)\)", text, maxsplit=1, flags=re.I)[0]

    # Two rows contain parenthetical clarifications. Professor Bot also quotes
    # Anna twice inside brackets. Other bracketed spans are stage directions.
    if key in {(2, 2, 2), (2, 12, 22)}:
        return [text]
    start = 0
    parts = []
    for aside in _PARENTHESES.finditer(text):
        parts.append(text[start:aside.start()])
        if key[:2] == (2, 13) and aside[0].startswith("(Anna:"):
            parts.append(aside[0].partition(":")[2][:-1])
        start = aside.end()
    parts.append(text[start:])
    return [part.strip() for part in parts if re.search(r"\w", part)]


class LessonParser(HTMLParser):
    """Keep the original named rows for integrity checks and index spoken excerpts separately."""

    def __init__(self, episode: int = 1, level: int = 1):
        super().__init__()
        self.lesson = (level, episode)
        self.dialogue: dict[int, str] = {}
        self.pending = {
            index: (prior, prefix, fingerprint)
            for index, prior, prefix, fingerprint in CONTINUATIONS.get(f"{level}.{episode}", [])
        }
        self._unnamed = 0
        # Named rows retain their original 1-based IDs, independent of these additions.
        self._continuation = 1000
        self._fragment = 2000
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
                if line.strip():
                    self._line(line)

    def _line(self, line: str) -> None:
        speaker, _, text = line.partition(":")
        speaker = speaker.strip()
        text = " ".join(text.split())
        if text and re.fullmatch(r"[A-Za-z][A-Za-z0-9 .’'&-]{0,29}", speaker):
            row = speaker + ": " + text
            self.rows.append(row)
            frame = len(self.rows)
            if speaker.casefold() in {"music", "note", "lyrics", "exercise", "quiz"}:
                return
            if (*self.lesson, frame) in _INLINE_COLONS:
                text = row
        else:
            self._unnamed += 1
            expected = self.pending.pop(self._unnamed, None)
            if expected is None:
                return
            prior, prefix, fingerprint = expected
            line = " ".join(line.split())
            if len(self.rows) != prior or digest(line) != fingerprint:
                raise ProviderUnavailable(UNVERIFIED)
            self._continuation += 1
            frame = self._continuation
            text = line[prefix:].strip()

        for index, part in enumerate(_spoken_parts((*self.lesson, frame), text)):
            if index:
                self._fragment += 1
                frame = self._fragment
            self.dialogue[frame] = part


def parse_page(html: str, episode: int, level: int = 1) -> LessonParser:
    parser = LessonParser(episode, level)
    parser.feed(html)
    parser.close()
    if (parser.canonical != [SERIES[level][episode]["url"]] or len(parser.titles) != 1
            or not re.match(rf"Lesson\s+{episode}\b", parser.titles[0], re.I)
            or parser.sections != 1 or not parser.rows or parser.pending):
        raise ProviderUnavailable(UNVERIFIED)
    return parser
