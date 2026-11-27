"""Open vocabulary metadata; never evidence of an expression appearing in a work.

CEFR-J rows are headword/POS references, not sense or idiom grades. wordfreq is
queried through its installed library, with its data and attribution intact.
Only an exact headword lookup is exposed: no estimated multi-token frequencies.
"""

import csv
from functools import lru_cache
from pathlib import Path

CEFR_PATH = Path(__file__).resolve().parents[2] / "data/vocabulary/cefrj-vocabulary-profile-1.5.csv"
CEFR_URL = "https://github.com/openlanguageprofiles/olp-en-cefrj"
FREQUENCY_URL = "https://github.com/rspeer/wordfreq"


@lru_cache(maxsize=1)
def _cefr_rows(version: int) -> dict[str, list[dict]]:
    rows: dict[str, list[dict]] = {}
    with CEFR_PATH.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            word = row["headword"].strip().casefold()
            level, pos = row["CEFR"].strip(), row["pos"].strip()
            if level in {"A1", "A2", "B1", "B2"}:
                entry = {"level": level, "pos": pos}
                if entry not in rows.setdefault(word, []):
                    rows[word].append(entry)
    return rows


def vocabulary_evidence(word: str, language: str, kind: str) -> dict:
    reference = {"cefr_levels": [], "cefr_entries": [], "cefr_source_url": None, "cefr_note": None}
    result = {"frequency": None, "reference": reference}
    if kind != "word":
        return result
    if language == "en" and CEFR_PATH.is_file():
        entries = _cefr_rows(CEFR_PATH.stat().st_mtime_ns).get(word.strip().casefold(), [])
        if entries:
            reference.update({
                "cefr_levels": sorted({entry["level"] for entry in entries}),
                "cefr_entries": entries,
                "cefr_source_url": CEFR_URL,
                "cefr_note": "CEFR-J 1.5 · Tono Laboratory, TUFS. 품사별 표제어 등급이며, 이 문맥의 뜻이나 숙어에 부여된 등급은 아닙니다.",
            })
    try:
        from wordfreq import freq_to_zipf, get_frequency_dict

        # Do not combine token frequencies for phrases, or infer unattested forms.
        frequency = get_frequency_dict(language).get(word.strip().casefold())
        if frequency:
            result["frequency"] = {"zipf": round(freq_to_zipf(frequency), 2), "source_url": FREQUENCY_URL}
    except (ImportError, OSError, LookupError):
        # Missing frequency metadata cannot manufacture a difficulty or prevent
        # learning from already verified, editorially reviewed evidence.
        pass
    return result
