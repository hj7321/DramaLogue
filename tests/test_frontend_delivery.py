import os

import pytest
from fastapi.responses import FileResponse
from fastapi.testclient import TestClient

from backend import main


@pytest.mark.parametrize("url", ["/", "/index.html", "/?ui=en&mode=demo"])
def test_returning_visitors_receive_the_current_asset_urls(tmp_path, monkeypatch, url):
    monkeypatch.setattr(main, "DIST", tmp_path)
    index = tmp_path / "index.html"
    old = b'<script src="/assets/index-old.js"></script><link href="/assets/index-old.css">'
    current = old.replace(b"old", b"new")
    index.write_bytes(old)
    old_stat = index.stat()
    old_headers = FileResponse(index, stat_result=old_stat).headers

    index.write_bytes(current)
    os.utime(index, ns=(old_stat.st_atime_ns, old_stat.st_mtime_ns))
    response = TestClient(main.app).get(url, headers={
        "If-None-Match": old_headers["etag"],
        "If-Modified-Since": old_headers["last-modified"],
    })

    assert response.status_code == 200
    assert response.content == current
    assert response.headers["content-type"].startswith("text/html")
    assert response.headers["cache-control"] == "no-store"
    assert "etag" not in response.headers
    assert "last-modified" not in response.headers
