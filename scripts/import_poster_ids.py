"""Refresh the local Wikidata-to-IMDb title ID index without fetching any images."""

from __future__ import annotations

import json
import re
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from scripts.import_catalog import UA, load, save

# The University of Freiburg hosts a queryable index of the public Wikidata dump.
ENDPOINT = "https://qlever.dev/api/wikidata"
BATCH_SIZE = 2000


def title_ids(works: list[str]) -> dict[str, str]:
    if not works or len(works) > BATCH_SIZE or any(not re.fullmatch(r"wd:Q[1-9][0-9]*", key) for key in works):
        raise ValueError("Only known Wikidata items in a single bounded batch are accepted.")
    query = f"""PREFIX wd: <http://www.wikidata.org/entity/>
        PREFIX wdt: <http://www.wikidata.org/prop/direct/>
        SELECT ?work ?imdb WHERE {{ VALUES ?work {{ {' '.join(works)} }} ?work wdt:P345 ?imdb }}"""
    request = Request(ENDPOINT, data=urlencode({"query": query}).encode(), headers={
        "User-Agent": UA, "Accept": "application/sparql-results+json",
    })
    with urlopen(request, timeout=45) as response:
        result = json.load(response)
    entities = {"http://www.wikidata.org/entity/" + key[3:]: key for key in works}
    candidates = {key: set() for key in works}
    for row in result["results"]["bindings"]:
        key = entities.get(row["work"]["value"])
        imdb = row["imdb"]["value"]
        if key and re.fullmatch(r"tt[0-9]{7,10}", imdb):
            candidates[key].add(imdb)
    return {key: next(iter(values)) for key, values in candidates.items() if len(values) == 1}


def main():
    works = [*load("catalog.json", []), *load("discovered-works.json", [])]
    keys = sorted({w["id"] for w in works if w["source_id"] == "wikidata" and not w["is_demo"]})
    if not keys:
        raise SystemExit("No Wikidata titles to check.")
    registry = {}
    for start in range(0, len(keys), BATCH_SIZE):
        if start:
            time.sleep(1.5)
        batch = keys[start:start + BATCH_SIZE]
        registry.update(title_ids(batch))
        print(f"{start + len(batch)} / {len(keys)} works checked, {len(registry)} IDs", flush=True)
    # A failed response must never replace a complete, working snapshot.
    if not registry:
        raise SystemExit("No title IDs returned. Existing snapshot left intact.")
    save("work-imdb.json", registry)


if __name__ == "__main__":
    main()
