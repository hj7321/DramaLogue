# DramaLogue 출처 이용 허가 요청 안내

확인일: 2026-11-23. 이 문서는 연락을 위한 초안이며 허가나 법률 판단을 대신하지 않습니다. 이메일은 발송하지 않았습니다.

## 누구에게 무엇을 요청할까

사이트 운영자의 **자동 접근/API 이용 허가**와 해당 작품 권리자의 **대사·번역·이미지 재사용 허가**를 구분합니다. 운영자가 두 권한을 모두 줄 수 있는지 먼저 확인하고, 권한이 없다면 담당 권리자나 대리인을 소개해 달라고 요청합니다. 저작권청이 앱 이용을 대신 허가하는 절차가 아닙니다.

길모어 걸스와 가십걸의 출처인 Forever Dreaming은 [공식 소개 페이지](https://transcripts.foreverdreaming.org/app.php/aboutus)에 **webmaster@foreverdreaming.org**를 안내합니다. [저작권 정책](https://transcripts.foreverdreaming.org/copyright)은 링크 안내와 일부 개인 이용, 출처를 밝힌 짧은 발췌를 언급하지만 별도의 수집·색인 제한도 두고 있으며, TV 작품의 권리를 보유하지 않는다고 설명합니다. 따라서 짧은 문장이라는 이유로 DramaLogue의 자동 검색·번역·영구 저장까지 허용된 것으로 처리하지 않습니다.

1. 위 연락처로 아래 초안을 보내 접근 방식/API 제공 가능 여부와 권한 범위를 문의합니다.
2. 작품·판본·시즌/회차 범위, 앱 사용 방식, 이용자·공개 여부를 구체적으로 적습니다. 현재는 개인 기기의 로컬 MVP이며 배포·상업화는 별도 협의 대상입니다.
3. 표시, 번역, 자동 접근, AI 처리, 저장, 내보내기, 이미지 사용을 **각각** 허용/불허로 답변해 달라고 요청합니다. 필요 없는 AI 전송이나 이미지 권한까지 필수 묶음으로 요구하지 않습니다.
4. 허가자의 권한·허가 대상·기간·지역·대가·출처 표시·철회 및 삭제 조건을 확인합니다. 이메일 회신이 단순 안내인지 최종 허가인지 확인하고, 계약 서명을 요구하면 계약 체결 전 활성화하지 않습니다. 답이 없는 상태도 허가가 아닙니다.
5. 최종 승인 문서와 조건을 보관하고 `RightsPolicy` 및 출처 어댑터에 승인된 범위만 반영합니다. 접근 경로·회차·문장 검증 테스트 후 연결합니다. 계약 원문이나 연락 담당자의 개인정보는 공개 저장소에 넣지 않습니다.

[미국 의회도서관의 안내](https://www.loc.gov/legal/security-copyright-and-privacy/understanding-copyright/)도 권리자를 확인하고, 자료·목적·기간 등 구체적 이용 범위를 제시해 서면으로 허가를 받도록 설명합니다. 실제 계약·상업 이용 범위는 해당 권리자와 확인하고 필요한 경우 법률 검토를 받습니다.

## 발송 전 채울 항목

| 항목 | 요청할 내용 |
|---|---|
| 신청인 | 실제 이름/단체명, 연락처, 앱 설명, 로컬 MVP 화면 |
| 대상 | Gilmore Girls (2000), Gossip Girl (2007), 허용받을 시즌/회차·판본·언어 |
| 자동 접근 | 공식 API/허용 URL, 질의 시점에만 접근, 요청 속도·일일 한도, 캐시 TTL |
| 표시 | 단어·확정 의미당 최대 5개, 발췌 길이는 공급자와 협의, 전체 대본 제공 없음 |
| 번역·해설 | 한국어 번역 및 문맥 설명을 만들 수 있는지 |
| AI 처리 | 별도 선택 권한. 제공자·처리 목적·보존 조건을 밝히고 승인 전 비활성 |
| 보존 | 학습장 자동 기록, 사용자 선택 단어장, 기기 로컬 영구 보존 가능 여부 |
| 내보내기 | Markdown/CSV/복사에 발췌·번역을 포함할 수 있는지 |
| 이미지 | 포스터/스틸은 별도 권한. 크기·호스팅·저작자 표시 조건 |
| 계약 조건 | 기간·지역·공개/상업 이용·비용·사용량·크레딧·철회·삭제·재허가 권한 |

발췌 한도를 240자로 설정해도 법률상 자동 허용 기준이 되는 것은 아닙니다. 저장이 불허되면 텍스트와 번역을 기기에 쓰지 않고 허용된 검색 정보·출처 링크만 남길 수 있도록 앱을 구성했습니다.

## 영어 문의 초안

Subject: Permission inquiry — on-demand transcript lookup for DramaLogue

Hello Forever Dreaming team,

My name is [name]. I am developing DramaLogue, a local language-learning prototype with a Korean interface. I would like to discuss a permitted way to look up short dialogue excerpts from Gilmore Girls (2000) and Gossip Girl (2007). Please confirm the seasons, episodes and transcript editions that could be covered.

The learner selects a title, enters a word and confirms the intended meaning. Only then would the app query an approved API or endpoint. It would verify the source and show up to five short excerpts for that word and meaning, with clear attribution and direct links. We do not intend to collect or store complete transcripts or build a full-text transcript index.

Could you confirm separately whether you can authorize:

- Automated, on-demand access through an approved endpoint, with your rate limits and caching rules;
- Display of short excerpts, with a length limit and attribution format you specify;
- Korean translations and explanations of those excerpts;
- Persistent storage on the user's own device in an automatic search journal and a manually selected vocabulary notebook;
- User export/copy of permitted excerpts and translations as Markdown or CSV?

External AI processing and poster/still use would require separate approval and are not part of our currently enabled transcript workflow. If any of the above uses are unavailable, please identify which can be supported, including a links-only option.

Please also confirm whether you have authority to license the underlying programme dialogue for these uses, or whether we should contact a studio or another rights holder separately. A referral to the appropriate rights contact would be appreciated.

The present project is a local MVP without public distribution or paid API use. Please let us know the applicable territory, term, fees, reporting, attribution, withdrawal/deletion conditions and any additional approval needed before future public or commercial use. We would not activate content access before the necessary permissions and any required agreement are in place.

Thank you,
[name / organisation]
[contact details]
[private demo or screenshots, if appropriate]
