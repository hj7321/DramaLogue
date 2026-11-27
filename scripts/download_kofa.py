"""Download only the official, unrestricted KOFA metadata archive.

Honours the public download-limit check. Never bypasses CAPTCHA. Only the
scenario *catalogue* CSV is extracted into the project, not screenplay texts.
"""
import http.cookiejar
import io
import json
from pathlib import Path
import re
import urllib.parse
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PAGE = "https://www.data.go.kr/data/3059425/fileData.do"
HEADERS = {"User-Agent": "DramaLogue/0.1 (KOFA open metadata import)", "Referer": PAGE}


def download():
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def get(url, data=None):
        return opener.open(urllib.request.Request(url, data=data, headers=HEADERS), timeout=60)
    html = get(PAGE).read().decode("utf-8")
    match = re.search(r"fn_fileDataDown\('3059425',\s*'([^']+)',\s*'([^']*)',\s*'([^']+)'", html)
    if not match:
        raise RuntimeError("Official metadata download link changed; manual inspection required")
    detail, attachment, serial = match.groups()
    params = {"publicDataDetailPk": detail, "publicDataPk": "3059425", "atchFileId": attachment,
              "fileDetailSn": serial, "publicDataTyCode": "PR0051"}
    info = json.load(get("https://www.data.go.kr/tcs/dss/selectFileDataDownload.do?" + urllib.parse.urlencode(params)))
    if not info.get("status"):
        raise RuntimeError("Official portal did not grant this download")
    params = {"atchFileId": info["atchFileId"], "fileDetailSn": info["fileDetailSn"]}
    limit = json.load(get("https://www.data.go.kr/cmm/cmm/check-limit.json", urllib.parse.urlencode(params).encode()))
    if limit.get("needCaptcha", True):
        raise RuntimeError("Official portal requires CAPTCHA; download stopped")
    name = info["dataSetFileDetailInfo"].get("dataNm", "KOFA metadata")
    params["dataNm"] = name
    url = "https://www.data.go.kr/cmm/cmm/fileDownload.do?" + urllib.parse.urlencode(params)
    with get(url) as response:
        if response.headers.get("Content-Length") and int(response.headers["Content-Length"]) > 150_000_000:
            raise RuntimeError("Metadata archive exceeds the expected size; inspect before download")
        payload = response.read(150_000_001)
    if len(payload) > 150_000_000:
        raise RuntimeError("Metadata archive too large")
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        candidates = [item for item in archive.infolist() if item.filename.endswith("/시나리오.csv")]
        if len(candidates) != 1:
            raise RuntimeError("Expected one scenario metadata CSV; archive schema changed")
        item = candidates[0]
        if item.file_size > 150_000_000:
            raise RuntimeError("Scenario metadata size exceeds limit")
        raw = archive.read(item)
    folder = ROOT / "data" / "downloads"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / "kofa-scenarios.csv"
    target.write_bytes(raw)
    manifest = {"source_url": PAGE, "file_name": name, "archive_bytes": len(payload), "csv_bytes": len(raw),
                "archive_member": item.filename, "permission": "이용허락범위 제한 없음", "content": "시나리오 소장 메타데이터만; 대사 본문 없음"}
    (folder / "kofa-download.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False))
    print("Saved:", target)


if __name__ == "__main__":
    download()
