"""Refresh the compact, distributable snapshots after a metadata import."""

import gzip
import shutil
from pathlib import Path


def main():
    data = Path(__file__).resolve().parents[1] / "data"
    paths = [data / "kofa-assets.json", *(data / "dictionaries" / f"{lang}.json" for lang in ("en", "ja", "ko"))]
    for source in paths:
        if not source.is_file():
            raise FileNotFoundError(source)
    for source in paths:
        target = source.with_suffix(".json.gz")
        with source.open("rb") as raw, target.open("wb") as packed:
            with gzip.GzipFile(filename="", fileobj=packed, mode="wb", mtime=0) as stream:
                shutil.copyfileobj(raw, stream)


if __name__ == "__main__":
    main()
