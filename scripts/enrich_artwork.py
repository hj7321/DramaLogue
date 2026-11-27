"""Add verified free image metadata to a separate registry; no image bytes stored."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.adapters.artwork import ArtworkError, image_candidates, resolve_artwork  # noqa: E402


def read(name, fallback):
    path = ROOT / "data" / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else fallback


def save(registry, name="work-images.json"):
    path = ROOT / "data" / name
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=200, help="Maximum known works to inspect, never an entire external site.")
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--delay", type=float, default=1.0)
    parser.add_argument("--refresh", action="store_true", help="Recheck previously inspected work IDs and licences.")
    args = parser.parse_args()
    if not 1 <= args.limit <= 10000 or args.offset < 0 or args.delay < 0.5:
        parser.error("limit 1..10000, offset >= 0, delay >= 0.5 required")
    works = {w["id"]: w for w in read("catalog.json", [])}
    discovered = read("discovered-works.json", [])
    if isinstance(discovered, dict):
        discovered = list(discovered.values())
    works.update({w["id"]: w for w in discovered})
    identifiers = sorted(works)[args.offset:args.offset + args.limit]
    registry = read("work-images.json", {})
    progress = read("artwork-progress.json", {})
    start_count = len(registry)
    candidates_count = 0
    checked_count = 0
    failures = []
    for offset in range(0, len(identifiers), 50):
        group = [identifier for identifier in identifiers[offset:offset + 50]
                 if args.refresh or (identifier not in registry and identifier not in progress)]
        if not group:
            continue
        previous_images = {identifier: registry[identifier] for identifier in group if identifier in registry}
        try:
            candidates = image_candidates(group)
            if args.refresh:
                for identifier in group:
                    registry.pop(identifier, None)
            time.sleep(args.delay)
            candidates_count += len(candidates)
            # One candidate per work at a time, at most five extmetadata files.
            for choice in range(2):
                pending = [(identifier, values[choice]) for identifier, values in candidates.items()
                           if identifier not in registry and len(values) > choice]
                for start in range(0, len(pending), 5):
                    batch = {identifier: [filename] for identifier, filename in pending[start:start + 5]}
                    registry.update(resolve_artwork(batch))
                    checked_count += len(batch)
                    save(registry)
                    time.sleep(args.delay)
            for identifier in group:
                progress[identifier] = {
                    "checked_at": datetime.now(timezone.utc).isoformat(),
                    "status": "available" if identifier in registry else "no_approved_image" if identifier in candidates else "no_p18_image",
                }
            save(registry)
            save(progress, "artwork-progress.json")
            print(f"works={min(offset + 50, len(identifiers))}/{len(identifiers)} candidates={candidates_count} licence_checked={checked_count} available={len(registry)}", flush=True)
        except ArtworkError as exc:
            if args.refresh:
                # An outage is not a licence revocation; preserve prior valid records.
                registry.update(previous_images)
                save(registry)
            failures.append(str(exc))
            print(str(exc), flush=True)
            # Stop after an upstream error; do not hammer rate limits or overwrite existing art.
            break
    print(json.dumps({"inspected_scope": len(identifiers), "candidates": candidates_count,
                      "licence_checked": checked_count, "added": len(registry) - start_count,
                      "available": len(registry), "issues": failures}, ensure_ascii=False), flush=True)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
