# DramaLogue 출처와 범위

초기 원문 출처 조사는 2026-11-17, Wikidata 수입 결과 정리는 2026-11-24 기준입니다. 2026-12-27 기준으로 [VOA Learning English 전 82화](#voa-learning-english)의 공식 대화문 전체와 [《Sita Sings the Blues》](implementation-contract.md#첫-영화로-검색부터-단어장까지-검증)의 공식 영어 대사 일부를 연결했습니다. 공개 열람 가능성과 앱의 검색·표시·번역·영구 보존 권리를 별도로 판단합니다. 출처 레지스트리에서 확인하지 못한 행위는 차단합니다.

## 현재 연결된 메타데이터

별도로 **한국어 위키낱말사전의 한국어 풀이 사전**을 연결했습니다. Kaikki의 공식 배포판에서 영어·일본어·한국어 표제어 95,567개를 선별했으며 대사 자료와 구분합니다. 출처·버전·CC BY-SA 4.0·언어별 범위·변환 내역은 [사전 안내](dictionaries.md)를 확인하세요.

### Wikidata

[CC0 라이선스](https://www.wikidata.org/wiki/Wikidata:Licensing), [공식 데이터 접근 정책](https://www.wikidata.org/wiki/Wikidata:Data_access), [SPARQL API](https://query.wikidata.org/sparql)를 사용합니다. 작품별 `source_url`과 `provenance`는 실제 Wikidata 엔티티 페이지를 가리킵니다. 대사 원문은 수집하지 않습니다. 이미지 후보는 별도 Commons 파일 라이선스 검사를 거쳐 URL과 권리 근거만 저장합니다.

| 질의 범위 | 받아들인 레코드 | 상태 |
|---|---:|---|
| 미국 영어 영화 | 399 | 2페이지, 부분 · 제목 없는 1개 제외 |
| 영국 영어 영화 | 399 | 2페이지, 부분 · 제목 없는 1개 제외 |
| 미국 영어 TV 시리즈 | 400 | 2페이지, 부분 |
| 영국 영어 TV 시리즈 | 394 | 2페이지, 부분 · 제목 없는 6개 제외 |
| 일본 일본어 영화 | 399 | 2페이지, 부분 · 제목 없는 1개 제외 |
| 일본 일본어 TV 시리즈 | 400 | 2페이지, 부분 |
| 일본 일본어 애니메이션 시리즈 | 400 | 2페이지, 부분 |
| 한국 한국어 영화 | 400 | 2페이지, 부분 |
| 한국 한국어 TV 시리즈 | 400 | 2페이지, 부분 |

질의 범위 간 중복을 Wikidata ID로 합친 목록은 3,265개입니다. 별도 발견 목록에 길모어 걸스(2000), 가십걸(2007/2021), 《Sita Sings the Blues》를 추가해 **Wikidata 작품은 총 3,269개**입니다. 길모어 걸스와 가십걸의 한국어 별칭은 사용자 요청을 근거로 표시합니다. 영화 1,545개·애니메이션 시리즈 401개·일반 TV 시리즈 1,323개입니다. 원어 필드는 영어 1,547개·일본어 905개·한국어 795개·복수/미확인 22개입니다. 일반 TV만으로 실사라고 추정하지 않습니다. VOA 학습 시리즈 2편은 별도 출처로 집계합니다.

수입 자체는 2026-11-23 완료했고 전체 색인이 아닌 질의별 2페이지입니다. 2026-11-24 추가 공식 API 조회에는 서버 부하 및 HTTP 403 자동 접근 제한이 발생했습니다. 명시적 제한 확인 뒤 다른 호스트·User-Agent·접근 경로로 우회하지 않았습니다. 온라인 제목 검색의 정상·실패·부분 응답 처리는 격리 테스트로 검증하지만 실제 제공자 성공을 주장하지 않습니다.

### 한국영상자료원 소장자료목록DB

[공식 개방 데이터 페이지](https://www.data.go.kr/data/3059425/fileData.do)의 **이용허락범위 제한 없음** 조건을 확인했습니다. 공식 다운로드의 `한국영상자료원 소장자료목록DB_20260902` 안에 있는 `소장자료목록DB/시나리오.csv`를 사용합니다. 다운로드 기록은 `data/downloads/kofa-download.json`에 있습니다.

파일의 **113,880개 행·113,880개 고유 자료번호**를 수입했습니다. 이는 작품 수가 아니라 소장 자료 레코드 수이며 같은 제목의 여러 판본을 합치지 않습니다. 실제 열은 `자료구분`, `자료번호`, `제목`, `제작출판년도`, `감독저자`, `제작사출판사`, `언어`, `분량상영시간페이지`, `소장처`, `배가번호`, `기타제목`입니다. 소개 페이지와 달리 이 CSV에는 영화작품코드·제작국가·작품 원어가 없습니다. `source_work_id`는 미확인으로 두며 `언어`에서 원어를 추정하지 않습니다.

앱의 소장자료 검색은 원본 제목·별칭·자료번호를 조회합니다. 소장 자료와 실제 작품의 확정 연결, 대사 내용, 타임코드, 앱 재사용 권리는 확보하지 않았습니다. 소장 목록의 개방 조건은 개별 시나리오의 재사용 허가가 아닙니다.

## 대사 출처 조사 등록부

| 출처·확인 사례 | 자료/검색 범위·원문 확인 | 앱 연결 상태와 근거 |
|---|---|---|
| [IMSDb 전체 색인](https://imsdb.com/all-scripts.html), [10 Things I Hate About You](https://imsdb.com/scripts/10-Things-I-Hate-About-You.html) | 영어 영화 각본, 제목·장르 탐색. 해당 HTML 원문과 판본 확인 | [Disclaimer](https://imsdb.com/disclaimer.html)는 앱 재사용 라이선스가 아님. 내용 어댑터 비활성 |
| [Seinfeld 색인](https://imsdb.com/TV/Seinfeld.html), [Good News, Bad News 전사](https://imsdb.com/transcripts/Seinfeld-Good-News,-Bad-News.html) | 영어 전사와 회차 제목 확인. 전체 회차·영상 정확도 미확인, 타임코드 없음 | 동일한 재사용 제한. 전체 전사 수집 없음 |
| [BBC Script Library](https://www.bbc.co.uk/writers/scripts/), [Sherlock](https://www.bbc.co.uk/writers/scripts/tv-drama/sherlock) | 공식 각본 경로. 조사 도구 robots 제한으로 대사 본문 검증 실패 | [약관](https://www.bbc.co.uk/usingthebbc/terms/)·권리자 허가 확인 전 링크 전용 |
| [Script Slug](https://www.scriptslug.com/) | 영화·TV 각본 목록. 제한 확인 후 추가 자동 열람 중단 | [약관](https://www.scriptslug.com/legal)의 자동 접근·LLM 이용 제한. 서면 허가 필요 |
| [NEON FYC](https://neonratedawards.com/the-life-of-chuck) | 공식 각본 링크만 확인, 연결 문서 본문 미검증. 시즌 선별 목록 | 공개 FYC를 앱 표시·번역·저장 허가로 해석하지 않음 |
| [NKAC 색인](https://www.nkac-da.jp/search/all?era=a), [남자들의 여로 제1부 제1화](https://www.nkac-da.jp/detail/ST-00188) | 쇼와350선·헤이세이300선 선정 목록, 키워드 검색. 상세 메타데이터 확인, 스캔 대사 미검증 | [약관](https://www.nkac-da.jp/terms)의 상업 이용 서면 동의·권리자 허가 조건. 자동 내용 수집 없음 |
| [Jimaku 실사](https://jimaku.cc/dramas), [한자와 나오키](https://jimaku.cc/entry/2615), [3월의 라이온](https://jimaku.cc/entry/1315), [너의 이름은](https://jimaku.cc/entry/440) | 실사·애니·영화 파일 목록/언어 표기 확인. 본문을 내려받지 않아 문장·언어·회차 미검증 | [도움말](https://jimaku.cc/help)에 앱 콘텐츠 재사용 허가 확인 안 됨. 다운로드·크롤링 제외 |
| [Kitsunekko 일본어 목록](https://kitsunekko.net/dirlist.php?dir=subtitles/japanese/) | 디렉터리 목록만 확인. 전체 범위·본문 미검증 | 콘텐츠 라이선스 미확인, 링크 전용 |
| [JFROL](https://jfrol.jp/), [드라이브 마이 카 자료](https://jfrol.jp/detail/148697/) | 영화 시나리오 소장처·연도 등 위치 검색, 원문 아님 | 소장기관과 별도 이용 협의. 대사 API로 취급하지 않음 |
| [「괴물」 정식 시나리오 출판 안내](https://group.kadokawa.co.jp/information/promotional_topics/article-7739.html) | 정식 책 존재 확인. 영화에서 제외된 장면도 포함 | 구매와 앱 재사용 권리는 별개. 각본과 완성 영상 전사를 구분 |
| [KOFA 시나리오 검색](https://www.koreafilm.or.kr/library/search/scenarioSearch), [이용 안내](https://www.koreafilm.or.kr/service/faq) | 소장처/관내 열람 안내. 원문 대사 미확보 | [저작권정책](https://www.koreafilm.or.kr/pages/PC_00000096)에 따라 개별 개방 데이터만 사용 |
| [SBS 드라마](https://www.sbs.co.kr/ko/tv/drama), [파리의 연인](https://programs.sbs.co.kr/drama/pairs/main), [KBS 드라마](https://drama.kbs.co.kr/) | VOD·작품 탐색 경로만 확인. 자막 본문·언어·대사 검색 API 미확인 | 최신 자동 접근·재사용 조건 미확인. VOD 회차를 대본 확보 회차로 계산하지 않음 |
| [iMBC 대본 서비스 안내](https://www.imbc.com/broad/tv/infoguide/vod_guide/) | 과거 안내이며 현재 작품·회차별 제공 미검증 | [약관](https://help.imbc.com/rules/terms.html)의 서면 허가 없는 수집 제한. robots 허용과 별개로 비활성 |
| [OpenSubtitles API](https://opensubtitles.tawk.help/article/about-the-api) | 제목·식별자 검색 문서 확인, 대사 내부 검색·개별 자막 권리 미확인 | 인증 호출·자막 다운로드 없음. 계약 전 비활성 |

원문에서 직접 확인한 범위와 검색 색인에만 나타난 정보는 구분합니다. robots를 열지 못한 출처는 허용으로 판단하지 않습니다. 작품·회차·언어·판본과 실제 발췌를 검증할 수 없는 후보는 예문이 될 수 없습니다.

## 추가로 확인한 출처 색인 (2026-11-23)

[Gilmore Girls](https://transcripts.foreverdreaming.org/viewtopic.php?t=4411) 시즌 1–7과 [Gossip Girl (2007)](https://transcripts.foreverdreaming.org/viewtopic.php?t=9401) 시즌 1–6의 회차 색인을 확인했습니다. 개별 원문·자료 언어·영상 대사 정확도는 미검증입니다. 이 확인을 대사 확보 회차 수로 계산하지 않습니다.

[Forever Dreaming 정책](https://transcripts.foreverdreaming.org/copyright)은 링크 안내를 허용하면서 수집·색인을 제한하고, 사이트가 TV 작품 권리를 보유하지 않는다고 설명합니다. 자료 링크만 앱에 연결하며 자동 본문 접근·번역·저장·AI 전송은 차단합니다. [서면 허가 문의 초안](permissions.md)을 참고하세요. 가십걸 2021년 판본에 2007년 색인을 연결하지 않습니다.

### VOA Learning English

[Let’s Learn English - Level 1](https://learningenglish.voanews.com/p/5644.html) 52개 회차를 하나의 영어 학습 시리즈로 등록했습니다. 공식 색인의 제목과 링크는 `data/voa-lessons.json`에 있습니다. 난이도별 추천을 위해 대사 302줄에서 단어 338개와 숙어·구문 233개를 검토했습니다.

[Let’s Learn English - Level 2](https://learningenglish.voanews.com/p/6765.html)는 별도 시리즈로 등록했습니다. 번호가 붙은 정규 수업 1~30화의 제목과 URL을 `data/voa-level2-lessons.json`에 기록했습니다. 단원별 복습과 교사용 자료는 회차 수에서 제외했습니다. 대사 200줄에서 검토한 단어 209개, 숙어·구문 226개를 추천합니다. 두 시리즈의 원문과 캐시는 레벨과 회차를 함께 기준으로 구분합니다.

- **직접 검색** — 선택한 회차의 공식 `Conversation` 전체를 요청 시점에 대조합니다. 추천 목록에 없는 단어와 연속된 숙어도 검색합니다. `backend/domain/voa_match.py`가 영문 토큰, 대소문자, 축약형, 활용형을 비교하고 원문 위치를 보존합니다. 검토한 문맥과 사용자가 확정한 뜻이 일치하는 발화를 우선합니다. 나머지는 원문 일치와 뜻 미확인을 명시합니다. 번역이나 맥락을 추측하지 않습니다.

- **원문 대조** — `backend/adapters/voa_page.py`에서 회차별 공식 URL과 제목, 대화 구역을 확인합니다. `voa.py`는 화자와 순서를 포함한 대화의 SHA-256과 추천용 발화별 SHA-256을 대조합니다. 화자명이 생략되거나 표기가 다른 대사 91곳은 `data/voa-continuations.json`의 위치와 해시로 추가 검증합니다. 지문 양쪽에 있는 단어를 이어 붙여 숙어를 만들지 않습니다. Level 1의 `voa_review.py`(1화)와 `data/voa/02.json`~`52.json`, Level 2의 `data/voa-level2/01.json`~`30.json`에는 검증값, 한국어 번역·해설, 추천 표현과 뜻을 기록합니다. 영어 대화문 전문은 저장하지 않습니다. 영상과의 대조는 하지 않았습니다.
- **요청과 재사용** — 작품·회차 선택과 뜻 후보 조회는 로컬 자료를 사용합니다. 추천과 대사 검색에서 [접근 정책](https://learningenglish.voanews.com/robots.txt)을 확인하고 선택한 회차의 공식 페이지에만 요청합니다. 프로세스별로 회차 요청을 최소 2초 간격으로 조절합니다. 정책 확인 결과는 최대 1시간, 회차별 추천용 발췌와 마지막 검색의 일치 결과 최대 5개는 메모리에서 최대 60초 재사용합니다. 검색 표현, 뜻 검토 결과나 발췌 길이 제한이 바뀌면 새로 요청합니다. 정책이나 원문이 변경되면 검증이 끝날 때까지 예문 제공을 중단합니다.
- **조사 기록** — 조사 당시 일반 에이전트의 강의 목록·표본 세 회차·[공식 RSS](https://learningenglish.voanews.com/api/ziqiqil-vomx-tpemumqm) 경로에 차단 규칙은 없었습니다. RSS 응답의 첫 12,000바이트에서 회차 링크와 설명만 확인했습니다. 대사 내부를 검색하는 공식 API는 확인하지 못했습니다.
- **출처와 제외 범위** — [재사용 안내](https://learningenglish.voanews.com/p/6861.html)와 [저작권 안내](https://learningenglish.voanews.com/p/6021.html)를 근거로 VOA 자체 제작 대화문만 사용합니다. VOA Learning English, learningenglish.voanews.com, 강의명과 회차 URL을 표시하고 한국어 번역 주체를 DramaLogue로 밝힙니다. 제3자 자료·로고·영상·음성·음악·플레이어 설명·연습 문제·단어 목록은 제외합니다.
- **시범 운영 방침** — 검색 결과를 브라우저에 캐시하지 않습니다. 학습장·단어장과 복사·내보내기에는 표현, 확정한 뜻과 출처 링크만 남깁니다. 대사·번역·장면 맥락은 제외하며 외부 LLM에도 전송하지 않습니다. 범위를 확대할 때는 반복 접근, 저장 및 내보내기 조건을 `learningenglish@voanews.com`에 문의할 수 있습니다.

### SubsLikeScript (2026-11-28)

사이트의 작품 검색에서 두 시리즈의 원작 방영 연도와 시즌 1 첫 회(Pilot) 목록을 확인했습니다. 앱에는 작품별 회차 색인 링크를 제공합니다. 개별 회차의 자막 언어와 대사 본문은 미검증 상태입니다. [길모어 걸스(2000) 회차 목록](https://subslikescript.com/series/Gilmore_Girls-238784) · [가십걸(2007) 회차 목록](https://subslikescript.com/series/Gossip_Girl-397442)

운영자는 여러 웹사이트의 자막을 찾는 검색 서비스라고 설명합니다. 공개 안내에서 대사 재사용 허가를 확인하지 못했습니다. robots 정책은 일반 경로를 허용하고 TXT·SRT 다운로드 경로를 제외합니다. 앱에서 대사를 제공하려면 자동 조회 조건과 권리자의 발췌·번역·보존·내보내기 허용 범위를 각각 확인해야 합니다. 일반 문의 연락처는 홈페이지 하단에 있습니다. [운영자 안내](https://subslikescript.com/dmca) · [robots 정책](https://subslikescript.com/robots.txt) · [홈페이지](https://subslikescript.com/)

## 검색·사전 제공자

- [OpenAI 웹 검색](https://developers.openai.com/api/docs/guides/tools-web-search): 후보 URL 발견용 선택 어댑터만 준비. 현재 앱의 실검색 경로는 비활성이고 키·계약·호출 한도를 설정하지 않았습니다. 출처 재사용 권리를 대체하지 않습니다.
- [Brave 약관](https://api-dashboard.search.brave.com/app/documentation/general/terms-of-service): 기본 계약의 결과 저장 제한 때문에 기본 공급원에서 제외. URL 보존 권리도 따로 확인해야 합니다.
- [KOBIS 약관](https://www.kobis.or.kr/kobisopenapi/homepg/board/findProvisionInfo.do): 기본 조건의 복제·저장·재전송 제한 때문에 영구 통합 목록에 사용하지 않습니다.
- [Open English WordNet](https://github.com/globalwordnet/english-wordnet), [JMdict](https://www.edrdg.org/edrdg/licence.html), [한국어기초사전](https://krdict.korean.go.kr/kor/openApi/openApiRegister)은 후속 연결 대상입니다. 실제 모드에서는 한국어 위키낱말사전과 선택 작품의 문맥 풀이를 제공하며 직접 뜻을 입력할 수 있습니다.

권리 정책은 수집일·출처 링크·이용 조건과 함께 유지합니다. 실제 서비스를 공개하기 전 출처별 계약·상업 이용·지역·기간·파생 번역·사용자 내보내기 조건에 대한 검토가 필요합니다.
