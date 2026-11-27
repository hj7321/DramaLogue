"""Read imported JSON or the compressed snapshot shipped with the app."""

import gzip
import json
from pathlib import Path


def snapshot_path(path: Path) -> Path:
    return path if path.is_file() else path.with_suffix(path.suffix + ".gz")


def read_snapshot(path: Path):
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as stream:
            return json.load(stream)
    return json.loads(path.read_text(encoding="utf-8"))
