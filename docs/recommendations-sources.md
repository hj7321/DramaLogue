# 작품 표현 추천을 위한 어휘 자료 조사

확인일: **2026-11-25**. 대본·자막 전문을 수집하지 않았으며, 이 문서의 어휘 자료 이용 조건은 작품 대사 이용 권한과 별개입니다.

## 채택한 자료: CEFR-J 영어 난이도

[CEFR-J 공식 리소스](https://cefr-j.org/download_eng.html)는 영어 교재를 분석해 만든 어휘 목록의 연구·상업 이용을 출처 표기 조건으로 허용합니다. 원 사이트의 최신 연결은 1.6 ZIP이며, 이번에는 [CEFR-J가 제공한 자료를 배포하는 Open Language Profiles](https://github.com/openlanguageprofiles/olp-en-cefrj)의 **1.5 CSV**를 그대로 저장했습니다. 두 버전을 같다고 표시하지 않습니다.

- 파일: [`data/vocabulary/cefrj-vocabulary-profile-1.5.csv`](../data/vocabulary/cefrj-vocabulary-profile-1.5.csv).
- 7,799개 행. `headword`, `pos`, `CEFR`, `CoreInventory 1`, `CoreInventory 2`, `Threshold` 필드.
- A1/A2/B1/B2 수준을 단어와 품사에 연결합니다. 일부 주제 필드가 비어 있습니다.
- API 키·유료 서비스·추가 라이브러리 없이 Python 표준 `csv`로 읽을 수 있습니다.
- 원문 이용 조건과 저작자 표기를 [`ATTRIBUTION.md`](../data/vocabulary/ATTRIBUTION.md), 변경하지 않은 [`upstream README`](../data/vocabulary/CEFR-J-UPSTREAM-README.md)에 보존했습니다.
- 해당 데이터의 저작권은 Tono Laboratory, TUFS에 있습니다. 프로젝트 코드의 MIT License를 이 자료에 적용하지 않습니다.

현재 상/중/하 분류는 실제 작품과 데모 표현의 친숙도·추상성·관용적 의미를 검토해 직접 작성한 **앱의 학습용 추정 등급**입니다. CEFR-J는 이를 대체하지 않고 영어 단어의 품사별 표제어 등급을 별도 참고 정보로 제공합니다. 동일 표제어의 서로 다른 품사·등급은 함께 표시하며, 가장 낮은 등급을 문맥에 자동 적용하지 않습니다. 숙어에는 단어 표제어의 등급을 붙이지 않습니다.

## 연결한 자료: wordfreq 3.1.1 단어 빈도

`wordfreq==3.1.1`을 프로젝트 가상환경의 의존성으로 연결했습니다. [`backend/adapters/vocabulary.py`](../backend/adapters/vocabulary.py)는 라이브러리의 `get_frequency_dict(language)`에서 **표제어가 정확히 일치하는 항목만** 찾아 `freq_to_zipf`로 표시 값을 계산합니다. 별도 빈도 CSV를 만들거나 내보내지 않으며 라이브러리의 데이터와 고지를 함께 유지합니다.

- 단어 카드에만 빈도 참고값을 제공합니다. 숙어·여러 단어 표현에는 값을 붙이지 않습니다.
- 일치하는 표제어가 없으면 `null`로 남깁니다. 한국어 활용형·원형 차이 등으로 찾지 못한 값을 추정하지 않습니다.
- MeCab 추가 설치 없이 원 목록의 정확한 표제어만 조회합니다. Sudachi/Kiwi의 문장 토큰화 결과와 wordfreq의 단위를 동일시하지 않습니다.
- 빈도는 일반 자료의 사용 빈도이며 선택 작품의 출현 횟수나 해당 의미의 회화 빈도가 아닙니다. 자동 난이도 판정에도 사용하지 않습니다.
- 코드 Apache-2.0, 빈도 데이터 CC BY-SA 4.0. **Robyn Speer**와 포함 원자료의 귀속을 유지합니다. **SUBTLEX는 Marc Brysbaert 등의 공개 이용 가능한 자료**이며, 세부 인용은 아래 원본 고지·README에 보존했습니다.

공식 GitHub의 `v3.1.1` 태그는 존재하지 않습니다. 대신 `pyproject.toml`의 버전이 3.1.1인 [릴리스 커밋 `355ef19cfa40e8a691966c5224ee50b4f096f8fe`](https://github.com/rspeer/wordfreq/commit/355ef19cfa40e8a691966c5224ee50b4f096f8fe)에서 파일을 받았습니다. 커밋 메시지는 `v3.1.1: fix README`입니다. 실제 설치 버전과 확인한 [PyPI 3.1.1 배포](https://pypi.org/project/wordfreq/3.1.1/)를 구분 없이 최신 master로 대체하지 않았습니다.

| 원본 보존 파일 | SHA-256 |
|---|---|
| [`wordfreq-NOTICE.md`](../data/vocabulary/wordfreq-NOTICE.md) | `e2d8048d1fcb164b63de27f200b5436c4fb408d4958dca92dffc852ee0cef871` |
| [`wordfreq-LICENSE.txt`](../data/vocabulary/wordfreq-LICENSE.txt) | `262b51ebd3e7e29d3e5b82cb1fceefcf0a0db5627f119d4ad85157adfb6e16fe` |
| [`wordfreq-UPSTREAM-README.md`](../data/vocabulary/wordfreq-UPSTREAM-README.md) | `f10dea4b82f84be023c3a4beeb872480513e1b28523331e9eec8f50dba460a99` |

세 파일은 2026-11-25에 해당 커밋의 원본을 변경 없이 저장했습니다. LICENSE는 설치 패키지의 파일과 바이트 단위로 일치함을 확인했습니다.

## 검토한 빈도·일상성 자료

| 자료 | 확인한 내용과 접근 | 재사용 조건과 적용 판단 |
|---|---|---|
| [wordfreq](https://github.com/rspeer/wordfreq) | 영어·일본어·한국어를 포함하는 단어 빈도 라이브러리. Zipf 값과 언어별 토큰화 제공. 데이터는 대략 2021년까지의 사용을 반영하며 최신 유행 표현 순위가 아님 | 코드 Apache-2.0, 포함 데이터 CC BY-SA 4.0 및 [NOTICE](https://github.com/rspeer/wordfreq/blob/master/NOTICE.md)의 원자료 귀속. 라이브러리로 연결할 때 전체 고지 유지. 원문 콘텐츠 권리로 확대하지 않음 |
| [JMdict 공식 설명/DTD](https://www.edrdg.org/jmdict/jmdict_dtd_h.html) | 일본어 `ke_pri`/`re_pri` 상대적 보편성, `field` 전문 분야, `misc` 문체 등. 의학·법률·고어 등의 제외 근거로 활용 가능 | 일본어·영어 구성은 [EDRDG CC BY-SA 4.0](https://www.edrdg.org/edrdg/licence.html). 다른 언어 번역은 별도 권리. 원 배포 파일과 고지를 함께 사용해야 함. 이번 조사에서는 사전 본문을 수입하지 않음 |
| [한국어기초사전 공식 API](https://krdict.korean.go.kr/kor/openApi/openApiInfo) | `word_grade` 초급/중급/고급, 의미·주제 범주, 관용구·속담 검색 제공 | [등록/저작권 안내](https://krdict.korean.go.kr/kor/openApi/openApiRegister): 이메일 인증키 필요, 하루 50,000건. 기본 텍스트 CC BY-SA 2.0 KR, 멀티미디어 개별 조건. 키를 등록하기 전 호출하지 않음 |
| [UniversalCEFR 데이터 디렉터리](https://github.com/UniversalCEFR/universalcefr-data-directory) | Hugging Face의 언어 수준 자료를 원 출처·주석 방식·라이선스별로 찾을 수 있는 연구 디렉터리 | 호스팅 플랫폼 자체가 품질·권리 보증은 아님. 문장/문서 난이도 자료를 단어 난이도로 바꾸어 쓰지 않음. 이번에 별도 데이터 수입 없음 |

wordfreq의 빈도와 난이도는 서로 다른 필드로 유지합니다. 높은 빈도도 특정 전문 맥락, 고유명사, 뉴스 용법일 수 있습니다. 따라서 일상성은 빈도만의 기준이 아니라 의미·분야와 실제 사용 맥락을 함께 검토하는 제품 판단입니다. 분야가 의학이라고 `pain` 같은 일상어 전체를 제외하지 않고, 전문 의미를 제외하는 방향이 적합합니다.

wordfreq의 [다중 토큰 설명](https://github.com/rspeer/wordfreq#tokenization)은 여러 단어 입력의 결합 빈도가 추정치이며 드문 조합을 과대평가할 수 있다고 설명합니다. **숙어 전체의 실제 빈도**로 표기해서는 안 됩니다. 또 [형식 변환 안내](https://github.com/rspeer/wordfreq#can-i-convert-wordfreq-to-a-more-convenient-form-for-my-purposes-like-a-csv-file)는 별도 CSV로 분리하는 방식을 거부하며 토큰화 코드와 귀속을 함께 유지하도록 안내합니다. 소형 빈도 CSV를 임의로 만들지 않습니다. 일본어·한국어 토큰화의 추가 의존성이 있으므로 현재 Sudachi/Kiwi 분석 결과를 무조건 같은 단위로 취급하지 않습니다.

JMdict의 우선순위는 학습 난이도나 JLPT 등급이 아닙니다. [JLPT 공식 FAQ](https://jlpt.jp/sp/e/faq/index.html)는 현행 시험의 어휘·문법 목록을 공표하지 않는 이유를 설명합니다. 출처가 불명확한 GitHub/Hugging Face의 N1~N5 목록을 공식 등급으로 소개하지 않습니다. 검증된 수준 자료가 없는 일본어·한국어 데모 표현은 **앱의 학습용 추정 등급**으로 표시합니다.

## 추천 결과의 근거 분리

1. **작품에 등장함:** 허가된 원문/API의 문장과 작품·회차·언어를 대조한 근거가 필요합니다. 일반 사전이나 빈도 목록은 이를 입증하지 않습니다.
2. **일상 활용도:** 실제 뜻을 기준으로 대화·감정·약속·식사·이동 등의 일상 맥락을 선별하고 전문 의미, 고유명사, 고어 등을 제외합니다. 자동 분류의 근거가 없으면 검토 상태를 밝혀야 합니다.
3. **난이도:** 제공자가 부여한 수준과 DramaLogue의 상/중/하 변환 또는 추정을 별도로 저장·표시합니다. 빈도를 그대로 CEFR/JLPT로 표시하지 않습니다.
4. **한국어 풀이:** 기존 한국어 사전 출처와 라이선스를 유지합니다. 직접 작성한 데모 풀이와 외부 사전 풀이를 구분합니다.

가상 작품은 직접 작성한 데모 자료에서, 실제 작품은 아래 공식 출처에서 표현이 쓰인 구간을 확인합니다. 여러 구간에서 같은 뜻으로 사용된 표현은 한 카드에 근거를 모읍니다. 검색 시에는 확인한 뜻에 대응하는 원문만 보여 줍니다.

| 작품과 확인 범위 | 단어 | 숙어·구문 | 하 | 중 | 상 |
|---|---:|---:|---:|---:|---:|
| [VOA Level 1 · 전체 52화](https://learningenglish.voanews.com/p/5644.html) · 검토한 발화 302줄 | 440 | 261 | 565 | 133 | 3 |
| [VOA Level 2 · 전체 30화](https://learningenglish.voanews.com/p/6765.html) · 검토한 발화 200줄 | 231 | 248 | 241 | 211 | 27 |
| [Sita Sings the Blues](https://www.sitasingstheblues.com/transcript/Sita_transcription.txt) · 일반 대사 52줄 | 56 | 11 | 24 | 24 | 19 |

표에서는 같은 표현이 다른 회차에도 추천되면 각 회차에서 한 번씩 셉니다. [VOA 시범 연동](sources.md#voa-learning-english)에서 고유 표기는 Level 1이 단어 338개, 숙어·구문 233개이고 Level 2가 단어 209개, 숙어·구문 226개입니다. 이 숫자는 난이도별 추천에만 적용됩니다. 직접 입력한 단어와 숙어는 선택된 회차의 공식 대화문 전체에서 찾습니다. Level 1의 1화에서 `meet`와 `nice to meet you`는 하, 말을 꺼낼 때 쓰는 `well`과 제안 표현 `let's try that again`은 중에 해당합니다. 선택한 회차에 해당 난이도의 표현이 없으면 비워 둡니다.

활용된 구문은 검토한 표현 단위로 대조합니다. 예를 들어 `take care of`는 `taken care of`의 전체 범위를 강조합니다. `care`만 검색하면 이 숙어의 뜻으로 연결하지 않습니다. 사전 후보가 여러 개라면 검토한 사전 항목을 우선하며, 숙어와 사전에서 해당 뜻을 찾지 못한 단어에는 별도로 작성한 문맥 풀이를 제공합니다. 허가되지 않은 다른 작품에는 이 목록을 사용하지 않습니다.

## 확인 및 남은 제약

- CEFR-J CSV를 실제 내려받아 UTF-8 CSV 파싱, 행 수·필드·수준값·SHA-256을 확인했습니다.
- CEFR-J 1.6 ZIP의 공식 링크는 확인했지만 이번 구현에 수입하지 않았습니다.
- JMdictDB의 일부 웹 도움말은 비밀번호 화면을 반환했습니다. 우회하지 않았으며 공개 DTD와 라이선스 설명만 확인했습니다.
- 한국어기초사전 API 실제 응답은 키가 없어 시험하지 않았습니다. 앱에 이미 연결된 한국어 위키낱말사전 풀이와 다른 공급원입니다.
- 추천의 난이도·일상성 데이터가 작품 대사 표시·번역·저장을 허용하는 것은 아닙니다. 각 행위는 기존 권리 검사에 계속 따릅니다.
