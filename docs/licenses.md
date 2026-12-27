# 데이터·의존성 라이선스 안내

이 문서는 라이선스 확인 위치와 앱 적용 범위를 정리합니다. 공급원별 실제 계약·동봉 LICENSE/NOTICE가 우선하며, 공개 페이지라는 이유로 대본 재사용 권리를 부여하지 않습니다.

## 프로젝트 코드

DramaLogue에서 작성한 소스 코드에는 루트의 [MIT License](../LICENSE)를 적용합니다. [Open Source Initiative의 MIT 원문](https://opensource.org/license/mit)을 사용하며 저작권 표기는 `Copyright (c) 2026 DramaLogue contributors`입니다. npm 프로젝트 메타데이터에도 SPDX 식별자 `MIT`를 기록했습니다.

이 적용 범위에 제3자의 사전 데이터·외부 메타데이터·글꼴·패키지·대사 콘텐츠를 포함하지 않습니다. 아래 자료는 각 출처의 원래 라이선스와 고지를 유지합니다.

## 포함된 데이터

VOA Learning English(learningenglish.voanews.com)의 [Let's Learn English - Level 1 전 52화](https://learningenglish.voanews.com/p/5644.html)와 [Level 2 전 30화](https://learningenglish.voanews.com/p/6765.html)에서 VOA가 직접 제작한 영어 대화문 일부를 출처와 함께 표시합니다. [재사용 안내](https://learningenglish.voanews.com/p/6861.html)와 [저작권 안내](https://learningenglish.voanews.com/p/6021.html)를 참고했습니다. 제3자 자료와 로고·영상·음성·음악은 사용하지 않습니다.

한국어 번역·장면 맥락은 DramaLogue가 작성했습니다. VOA 회차별 ‘작품 문맥 풀이’에는 DramaLogue의 MIT를, 사전 뜻에는 해당 사전의 라이선스를 표시합니다. [VOA 시범 운영 방침](sources.md#voa-learning-english)에 따라 학습장·단어장과 복사·내보내기에 표현, 확정한 뜻과 출처 링크만 남깁니다. 대사와 번역, 장면 맥락은 제외합니다.

《Sita Sings the Blues》의 공식 영어 전사 발췌와 DramaLogue가 직접 작성한 한국어 번역·장면 맥락·작품 문맥 풀이는 CC BY-SA 3.0으로 제공합니다. 작품 제작자는 Nina Paley입니다. 원본 TXT의 고지를 근거로 발췌와 번역에 출처·라이선스·번역자 표시를 유지합니다. 검토한 대사 52줄의 번역 및 설명은 `backend/adapters/sita_review.py`에 있으며 사전 풀이에는 별도의 사전 라이선스를 적용합니다. 노래와 가사는 연결 범위에서 제외합니다. [공식 전사 TXT](https://www.sitasingstheblues.com/transcript/Sita_transcription.txt) · [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) · [영화 자체의 CC0 고지와 음악 예외](https://www.sitasingstheblues.com/license.html)

| 자료 | 범위 | 근거 |
|---|---|---|
| Wikidata 구조화 데이터 | 작품 메타데이터·별칭·식별자·명시된 제작국가/언어 등 | [CC0](https://www.wikidata.org/wiki/Wikidata:Licensing). 이미지·연결된 외부 본문은 포함 안 함 |
| 한국영상자료원 소장자료목록DB | 공식 배포판의 시나리오 소장 메타데이터 113,880건 | [공공데이터포털](https://www.data.go.kr/data/3059425/fileData.do)의 이용허락범위 제한 없음. 대본 본문 권리와 별개 |
| DramaLogue 데모 | 가상 작품·직접 작성한 연습 문장·해설 | 해당 데모의 표시·로컬 보존·내보내기 허용을 `/api/demo/rights`에 명시. 실제 작품/인물 인용이 아님 |
| 한국어 위키낱말사전 기여자 · Kaikki/Wiktextract | 영어·일본어·한국어의 한국어 정의 113,544개, 표제어 95,567개 | [공식 배포·원저작권 안내](https://kaikki.org/kowiktionary/), [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). 원문 항목 링크·기여자·라이선스·변경 내역을 보존. 예문·인용·이미지·음성 제외 |

## 주요 의존성

추천 기능은 **CEFR-J Wordlist 1.5**를 출처 표기 조건으로 사용합니다. 저작권자는 **Tono Laboratory, Tokyo University of Foreign Studies**, 편찬자는 **Yukio Tono**입니다. 원본 CSV·이용 조건·배포 출처는 [어휘 자료 귀속](../data/vocabulary/ATTRIBUTION.md)과 [upstream README](../data/vocabulary/CEFR-J-UPSTREAM-README.md)에 보존합니다. 앱의 자체 난이도를 CEFR-J 공식 등급으로 소개하지 않습니다.

**wordfreq 3.1.1 — Robyn Speer**의 코드는 Apache-2.0, 포함 빈도 데이터는 CC BY-SA 4.0 및 원자료별 고지를 따릅니다. [LICENSE](../data/vocabulary/wordfreq-LICENSE.txt), [NOTICE와 원자료 귀속](../data/vocabulary/wordfreq-NOTICE.md), [원본 README](../data/vocabulary/wordfreq-UPSTREAM-README.md)를 함께 보존합니다. 원본 라이브러리로 표제어를 조회하며 별도 빈도 CSV를 배포하지 않습니다. 이 데이터의 조건을 MIT로 바꾸지 않습니다. 설치된 버전과 고지의 출처 커밋은 [추천 자료 조사](recommendations-sources.md)에 기록했습니다.

배포 버전은 `package-lock.json`, `requirements.lock.txt`에 기록합니다. npm 패키지의 LICENSE는 `node_modules/<package>`에, Python의 라이선스·고지는 `.venv/Lib/site-packages`의 배포 패키지 또는 `*.dist-info`에 보존됩니다. 실행 코드를 외부에 배포할 때 라이선스·저작권 고지를 함께 제공하세요.

- React, Vite, FastAPI, Pydantic, idb, LemmInflect 등은 각 배포 패키지의 LICENSE를 따릅니다. [LemmInflect](https://github.com/bjascob/LemmInflect)는 MIT입니다.
- [SudachiPy](https://github.com/WorksApplications/SudachiPy)·[SudachiDict](https://github.com/WorksApplications/SudachiDict)는 Apache-2.0 계열 고지와 사전에 포함된 [LEGAL](https://github.com/WorksApplications/SudachiDict/blob/develop/LEGAL)을 확인해야 합니다. 고정 조합은 SudachiPy0.6.11·core20260428입니다. 단어 사전 라이선스가 드라마 대본의 권리가 되지는 않습니다.
- 현재 [kiwipiepy](https://github.com/bab2min/kiwipiepy)0.24.1 및 배포 모델0.24.0의 라이선스·[Kiwi NOTICE](https://github.com/bab2min/Kiwi/blob/main/NOTICE)를 따릅니다. 과거 버전의 LGPL 안내를 현재 버전에 그대로 적용하지 않습니다.
- Lucide 아이콘은 해당 패키지의 ISC 고지를 따릅니다. 작품 포스터·상용 이미지 파일은 포함하지 않습니다.

## 화면 글꼴

사용자가 제공한 `PyeongChangPeace-Bold.ttf`(평창평화체, 파일 내부 굵기 700)를 `frontend/public/fonts`에 포함했으며 DramaLogue 로고명에만 적용합니다.

로고를 제외한 본문·메뉴·폼·학습 화면은 사용자가 제공한 부산단디고딕을 사용합니다. `BusanDandiGothic-L.otf`(300), `BusanDandiGothic-M.otf`(500), `BusanDandiGothic-B.otf`(700)를 같은 폴더에서 제공합니다. 원본 파일의 글리프를 변경하거나 부분 추출하지 않았으며, 포함되지 않은 일본어 한자 등의 글자는 시스템 글꼴로 대체합니다.

글꼴은 앱에서 직접 제공합니다. [평창군 공식 이용 조건](https://www.pc.go.kr/portal/intro/intro-summary/pcFont)은 무료 재배포를 허용하며 파일 복사·배포의 대가를 금지합니다. [부산광역시 공식 이용 조건](https://www.busan.go.kr/bhbusan)에 따라 부산단디고딕은 원본 파일을 유지하고 파일 판매나 복사·배포에 대한 비용을 청구하지 않습니다. 두 글꼴 모두 앱 코드의 MIT 라이선스 적용 대상에서 제외됩니다.

## 다른 사전과 후속 연결

- Open English WordNet은 [CC BY4.0 및 기반 WordNet 고지](https://github.com/globalwordnet/english-wordnet/blob/main/LICENSE.md)를 확인하고 양쪽 출처를 표시해야 합니다.
- JMdict의 구성 요소는 [EDRDG 조건](https://www.edrdg.org/edrdg/licence.html)을 따릅니다. 영어 풀이·다른 언어 번역의 권리를 구분하고 동일조건변경허락을 적용해야 합니다.
- 한국어기초사전 텍스트는 [CC BY-SA2.0 KR 안내](https://krdict.korean.go.kr/kor/openApi/openApiRegister)를 따르며, 멀티미디어는 개별 조건입니다. API 키·약관 확인이 필요합니다.

위 세 사전들의 실제 파일이나 API 키는 프로젝트에 포함하지 않았습니다. 현재 연결한 것은 한국어 위키낱말사전의 공개 배포 데이터입니다. 추출된 정의·수정본의 공유에는 출처·라이선스 표시와 동일조건변경허락을 유지합니다. 데이터의 라이선스를 앱 코드나 별도의 대사 자료 라이선스로 확대하지 않습니다. [사전 데이터와 변환 안내](dictionaries.md)를 확인하세요.
