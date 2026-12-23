# 작품 대표 이미지

이미지는 작품 메타데이터나 대사 이용 권한과 별도로 판정합니다. 이미지가 있는 카드도 대사 제공 권한이 생기지는 않습니다.

## 카드 포스터

카드형과 목록형 모두 아래 순서로 대표 이미지를 결정합니다.

1. Wikimedia Commons에서 확인한 같은 작품의 포스터를 우선 표시합니다. 스틸·타이틀 카드·키아트는 별도 출처 영역에서 볼 수 있습니다.
2. Commons 포스터가 없거나 표시되지 않으면, 해당 작품에 연결된 [IMDb 작품 ID(P345)](https://www.wikidata.org/wiki/Property:P345)로 [Metahub 포스터](https://github.com/Stremio/stremio-addon-guide/blob/master/docs/step3.md)를 불러옵니다. 제목 검색으로 추정하지 않습니다. 이미지가 로드되면 작품 정보에 포스터와 IMDb 링크를 표시합니다.
3. 포스터를 찾지 못하거나 요청이 실패하면 해당 카드에 [기존 일러스트](scene-art.md)를 표시합니다. 데모 작품에는 항상 일러스트를 씁니다.

브라우저는 필요한 이미지에 한해 작품 ID가 포함된 URL을 직접 요청하며 페이지 주소는 보내지 않습니다. 원격 이미지에는 인터넷 연결이 필요합니다. Metahub의 포스터 파일은 프로젝트에 저장하지 않습니다. 외부 포스터의 재사용 권한은 확인하지 않았으므로 공개 배포 시 제공 조건과 권리를 별도로 검토하세요.

### 작품 식별자 갱신

`data/work-imdb.json`은 카탈로그에 있는 작품의 Wikidata ID와 IMDb ID를 연결합니다. 초기 등록분은 3,269편 중 2,685편이며, 실제 표시 가능한 포스터 수는 원격 이미지 제공 여부에 따라 달라집니다. 다음 명령은 [QLever의 Wikidata 색인](https://qlever.dev/wikidata)을 조회해 작품별로 유효한 IMDb 작품 ID를 하나만 확인할 수 있는 경우에 등록합니다.

```powershell
.venv\Scripts\python.exe -m scripts.import_poster_ids
```

새 작품을 수입하거나 온라인에서 찾을 때도 P345를 확인합니다. 작품별로 가져온 최신 식별자를 먼저 사용하고 없으면 위 파일에서 조회합니다. `tests/test_poster_ids.py`와 `tests/e2e/catalog.spec.ts`에서 ID 검증과 포스터 로딩 실패 시 동작을 확인합니다.

## Wikimedia Commons 이미지 검토

`backend/adapters/artwork.py`는 해당 작품의 Wikidata QID에 명시된 **P18 이미지**만 후보로 사용합니다. 제목이 같은 다른 작품, 웹 이미지 검색 결과, 위키백과의 비자유 포스터, P154 로고를 자동으로 가져오지 않습니다. P18에는 촬영 장소·실제 사건·소품 사진도 들어 있으므로, **Commons 파일 설명이 해당 이미지를 포스터·스틸·타이틀 카드·키 아트라고 명시할 때만** 카드에 연결합니다. 단순 관련 사진은 기존 빈 카드 대신 사용하지 않습니다. 파일 설명에 근거한 유형과 설명 원문·출처 URL도 함께 기록합니다.

Commons의 공식 `imageinfo` API에서 각 파일의 라이선스 이름·라이선스 URL·저작자·출처 페이지·이미지 URL을 확인합니다. 명시적으로 일치하는 CC BY, CC BY-SA, CC0만 기본 허용합니다. Public domain은 단순한 문구만으로 판단하지 않고, 저작권 없음 표시와 Creative Commons Public Domain Mark URL이 함께 있을 때만 허용합니다. 지역 한정으로만 공공영역일 수 있는 파일이나 라이선스가 불분명한 파일은 비워 둡니다. 출처가 알려 주는 정보의 정확성은 별도 검토가 필요하므로 공개 서비스로 배포하기 전에도 파일별 출처를 확인해야 합니다.

파일은 수정·자르기 없이 카드 안에 맞춰 표시하고 저작자·원본 페이지·라이선스 링크를 제공합니다. API 응답의 HTML은 텍스트로 정리하며 실행하거나 HTML로 삽입하지 않습니다. 이미지가 로드되지 않으면 기존 카드 표시로 돌아갑니다.

### Commons 이미지 갱신

프로젝트 루트에서 다음 명령을 실행합니다. 새로운 의존성이나 API 키는 필요하지 않습니다.

```powershell
.venv\Scripts\python.exe scripts/enrich_artwork.py --limit 10000 --delay 1
```

- `data/work-images.json`: 작품 ID별로 검증된 이미지 URL·저작자·라이선스·확인 시각을 보존합니다. 이미지 파일 자체나 대사 본문은 저장하지 않습니다.
- `data/artwork-progress.json`: 이미 검사한 작품과 이미지 없음/허용 이미지 없음 상태를 기록합니다. 새 작품이 추가된 뒤 다시 실행하면 확인한 항목은 건너뜁니다.
- `data/artwork-rejected.json`: 초기 검사에서 자유 라이선스는 확인했지만 포스터·스틸 등의 근거가 없어 카드에서 제외한 관련 사진의 출처와 제외 이유입니다. 화면에 제공하는 이미지 등록부와 분리합니다.
- `--offset`, `--limit`: 현재 등록된 작품 목록 중 검사할 범위를 제한합니다. 외부 사이트 전체 색인을 크롤링하지 않습니다.
- `--refresh`: 기존 검사와 라이선스를 다시 확인합니다. 네트워크 실패는 허가 철회나 이미지 없음으로 해석하지 않습니다.

Wikidata는 한 요청에 최대 50개 작품, Commons의 무거운 `extmetadata`는 최대 5개 파일만 조회합니다. API의 maxlag/Retry-After를 존중하며 반복 실패 시 작업을 중단합니다. 이 경우 진행 범위를 전체 완료로 표시하면 안 됩니다. URL은 공식 Wikimedia 이미지 호스트와 Commons 출처 페이지로 제한하고, 임의 리다이렉트는 따라가지 않습니다.

원격 URL을 통한 표시이므로 카드 이미지를 보기 위해서는 인터넷 연결이 필요합니다. 오프라인 캐싱·배포용 이미지 다운로드는 현재 구현 범위에 포함하지 않습니다.

### Commons 이미지 확인 근거

- [Wikimedia Commons 외부 재사용 안내](https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia): 파일마다 저작자 표시와 라이선스 조건을 확인해야 하며, Commons가 대부분의 파일 저작권을 보유하는 것은 아닙니다.
- [공식 Imageinfo API 문서](https://www.mediawiki.org/wiki/API:Imageinfo): 파일 URL과 라이선스 등의 `extmetadata`를 조회하는 인터페이스입니다. 메타데이터 요청을 소규모로 나누도록 안내합니다.
- [Wikidata P18](https://www.wikidata.org/wiki/Property:P18): 작품 식별자와 이미지 파일의 연결 근거입니다.

확인 테스트는 `tests/test_artwork.py`에 있습니다. 출처·라이선스 불일치, 비자유/비상업 라이선스, 저작자 누락, 잘못된 호스트, 이미지 삭제, HTML 정리, 작품 ID 연결, API 지연 응답을 검증합니다.

## 2026-11-24 실제 연결 상태

최초 확보한 자유 라이선스 사진 5개는 장소·실제 사건·소품 등 관련 사진이어서 카드 제공에서 제외했습니다. `data/artwork-rejected.json`에 제외 근거를 남겼으며 현재 `work-images.json`의 실제 포스터 연결은 **0개**입니다. 추가 API 확인은 제공자의 서버 부하 및 자동 접근 제한으로 중단했습니다. 전체 작품에 적합한 이미지가 없다는 의미가 아닙니다. UI 표시·이미지 오류 fallback은 격리된 테스트 이미지로 검증합니다.
