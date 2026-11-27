"""Import Korean glosses from Kaikki's explicitly published Korean-edition dump.

No Wiktionary page crawling, translations, dialogue collection or API keys.
Only headwords, parts of speech and Korean definitions are extracted; quotations,
example sentences, audio, images and translation tables are not included.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "dictionaries"
RAW = OUTPUT / "raw" / "ko-extract.jsonl.gz"
SOURCE = "한국어 위키낱말사전 기여자 · Kaikki/Wiktextract"
SOURCE_URL = "https://kaikki.org/kowiktionary/"
DOWNLOAD_URL = "https://kaikki.org/dictionary/downloads/ko/ko-extract.jsonl.gz"
LICENSE = "CC BY-SA 4.0"
LICENSE_URL = "https://creativecommons.org/licenses/by-sa/4.0/"
LANGUAGES = {"en", "ja", "ko"}


def normalize(value: str) -> str:
    return unicodedata.normalize("NFKC", value).casefold().strip()


def extract_entry(entry: dict) -> tuple[str, str, list[dict]] | None:
    language, word = entry.get("lang_code"), entry.get("word")
    if language not in LANGUAGES or not isinstance(word, str) or not 0 < len(word) <= 80:
        return None
    candidates = []
    source_url = "https://ko.wiktionary.org/wiki/" + quote(word.replace(" ", "_"), safe="")
    for sense in entry.get("senses", []):
        if not isinstance(sense, dict) or sense.get("form_of") or "no-gloss" in sense.get("tags", []):
            continue
        glosses = sense.get("glosses", [])
        if not isinstance(glosses, list) or not all(isinstance(g, str) for g in glosses):
            continue
        definition = " ".join(" ".join(glosses).split())
        # Preserve published Korean wording; never turn an English gloss into Korean.
        if not 1 <= len(definition) <= 500 or not re.search("[가-힣]", definition):
            continue
        if re.search(r"(?:의|에 대한)\s*(?:과거|복수|분사|활용|굴절|변형|변이|약자|줄임말|이형태)|^(?:참고|참조|→)", definition):
            continue
        pos = str(entry.get("pos_title") or entry.get("pos") or "")
        digest = hashlib.sha256(f"{language}\0{word}\0{pos}\0{definition}".encode()).hexdigest()[:20]
        candidates.append({"id": "kowikt:" + digest, "definition": definition, "language": "ko",
                           "source_url": source_url, "pos": pos, "headword": word,
                           "license": LICENSE, "license_url": LICENSE_URL})
    return language, normalize(word), candidates


def import_file(raw: Path = RAW, output: Path = OUTPUT, *, source_version: str = "") -> dict:
    records: dict[str, dict[str, list]] = {lang: {} for lang in LANGUAGES}
    seen: dict[str, set] = {lang: set() for lang in LANGUAGES}
    counts = {lang: Counter() for lang in LANGUAGES}
    with gzip.open(raw, "rt", encoding="utf-8") as handle:
        for line in handle:
            entry = json.loads(line)
            if not isinstance(entry, dict):
                continue
            result = extract_entry(entry)
            if result is None:
                continue
            language, word, rows = result
            counts[language]["source_records"] += 1
            if not rows:
                counts[language]["excluded_records"] += 1
            for row in rows:
                if row["id"] not in seen[language]:
                    seen[language].add(row["id"])
                    records[language].setdefault(word, []).append(row)
    with raw.open("rb") as handle:
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
    output.mkdir(parents=True, exist_ok=True)
    summary = {}
    for language, entries in records.items():
        coverage = {**counts[language], "headwords": len(entries), "senses": len(seen[language]),
                    "scope": "한국어판 위키낱말사전의 한국어 풀이가 확인된 표제어 · 언어 전체를 포괄하지 않는 부분 사전"}
        payload = {"license": LICENSE, "license_url": LICENSE_URL, "source": SOURCE, "source_url": SOURCE_URL,
                   "definition_language": "ko", "source_version": source_version,
                   "download_url": DOWNLOAD_URL, "source_file_sha256": digest,
                   "imported_at": datetime.now(timezone.utc).isoformat(), "coverage": coverage,
                   "changes": "en/ja/ko 한국어 풀이만 선별·공백 정리·동일 뜻 중복 제거. 예문·인용·멀티미디어 제외.",
                   "entries": entries}
        target = output / f"{language}.json"
        temporary = target.with_suffix(".json.tmp")
        temporary.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        temporary.replace(target)
        summary[language] = coverage
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-version", default="", help="The published dump/extraction version verified on the source page")
    arguments = parser.parse_args()
    if not RAW.exists():
        parser.error(f"Place the official published archive at {RAW}. Download URL: {DOWNLOAD_URL}")
    print(json.dumps(import_file(source_version=arguments.source_version), ensure_ascii=False, indent=2))
