# DramaLogue implementation contract

Local-only approved MVP. Project files, dependencies and artifacts must stay under D:/dramalogue. No paid API calls, no secret inspection/reuse, no transcript crawling. Python3.11 FastAPI + React TS Vite. All JSON uses snake_case. All textual source content is untrusted plain text.

## Shared API
- GET /api/health -> {status:'ok', version:'0.1.0'}
- GET /api/catalog?mode=real|demo&language=en|ja|ko&q=&media_type=&country=&status=&cursor=&limit=24 -> {items:Work[],next_cursor:string|null,total:number,coverage:CatalogCoverage[]}
- GET /api/sources -> {sources:Source[],coverage:CatalogCoverage[],providers:{search_enabled:boolean,explanation_enabled:boolean,dictionaries:Record<string,string>}}
- POST /api/meanings {language,words:string[],mode} -> {items:[{word,candidates:[{id,definition,language,source,source_url}],status:'available'|'unconnected'|'not_found'}]}
- POST /api/search {mode,language,explanation_language:'ko'|'en' (English available in demo mode),work_ids:string[],term:{id,word,meaning,confirmed:true}} -> SearchResult. Server requires confirmed===true, nonblank meaning, 1+ matching works. Real mode rights-blocked returns status blocked with links, never fabricated quotes/fallback. HTTP validation errors 422, source failures represented in status.

Work = {id,title,original_title:string|null,aliases:string[],media_type:'live_action_series'|'anime_series'|'film'|'other',countries:string[],original_language:'en'|'ja'|'ko'|null,text_languages:string[],year:number|null,source_id,source_url,status:'metadata_only'|'text_listed'|'original_verified'|'rights_blocked'|'demo',verified_episode_count:number|null,declared_episode_count:number|null,is_demo:boolean,provenance:Record<string,string>,assets?:TextAsset[]}
TextAsset = {id,work_id,source_id,language:string|null,kind:'screenplay'|'transcript'|'subtitle'|'translated_subtitle'|'dub'|'demo',season:number|null,episode:number|null,episode_title:string|null,edition:string|null,has_timecodes:boolean,accuracy:string,source_url,rights:Rights}
Rights = {auto_access:boolean,display_excerpt:boolean,translate:boolean,send_to_llm:boolean,persist_text:boolean,retain_url:boolean,export_text:boolean,expires_at:string|null,evidence_url:string|null,note:string}
Source = {id,name,url,terms_url:string|null,robots_status,access_status,reuse_status,note,checked_at,rights:Rights}
CatalogCoverage = {source_id,scope,status:'not_connected'|'partial'|'complete_for_scope'|'blocked'|'demo',imported_count:number,checked_at:string|null,note}
Example = {id,work_id:string|null,work_title,original_title:string|null,media_type,countries:string[],year:number|null,season:number|null,episode:number|null,episode_title:string|null,language,kind,quote,segments:[{text,match:boolean}],match_type:'exact'|'inflected',meaning,explanation,context:string|null,source_id,source_name,source_url,verified_at,verification:'demo'|'source_verified',supplement_type:string|null,rights:Rights,retention_notice?:string}
SearchResult = {term_id,word,meaning,status:'complete'|'no_results'|'blocked'|'partial'|'error',selected_examples:Example[],supplement_examples:Example[],supplement_notice:string|null,links:[{title,url,reason}],issues:string[],searched_work_ids:string[],is_demo:boolean}

Frontend creates SearchSession {id,created_at,mode,language,explanation_language,works:Work[],terms:[{id,word,meaning,confirmed}],results:SearchResult[],status:'running'|'complete'|'partial'|'error'|'interrupted'}. IndexedDB handles persistence and rights sanitization, no browser history uploaded to server.
VocabularyEntry {id,number,language,word,meaning,examples:Example[],created_at,reviewed:boolean}. Manual only, independent copies, merge by normalized language+word+meaning and deduplicate example id; no renumber after deletion.

## UX/fixtures
Initial real mode shows real metadata, no selected favorites. Demo toggle explicit; fictional demo catalog has 3 works per language to exercise ordering. Recommended demo words: en light (빛, 가벼운), run (달리다), hope (희망); ja 光 (빛), 走る (달리다), 希望 (희망); ko 빛 (밝음), 달리다 (뛰어서 가다), 희망 (바라는 마음). Search light/光/빛 in first alphabetical demo work gives 5; run/走る/달리다 gives 1-4; hope/希望/희망 gives 0 selected +3 original fictional supplement examples. Unknown words=>0, no fake coverage. All demo sentences explicitly authored, not attributed to real people/works; supplement types display '명언(데모)'/'격언(데모)' or similarly unmistakable. Tests can exercise particle separately with exact labels.

## 실제 작품 대사 연동 계획

2026-11-27 기준, 로컬에서 연결한 첫 작품은 미국 애니메이션 영화 《Sita Sings the Blues》다. 제작자 공식 자료실에서 영어 전사 TXT와 라이선스 고지를 확인했다. 공식 robots 정책은 요청 간격 10초다. 로컬 검색·저장·내보내기를 확인했으며, Vercel 다중 서버에는 공유 요청 간격 설정이 필요하다. [공식 자료실](https://www.sitasingstheblues.com/press.html) · [영어 전사 원문](https://www.sitasingstheblues.com/transcript/Sita_transcription.txt)

### 첫 영화로 검색부터 단어장까지 검증

- [x] **접근 방식 확인.** 공식 TXT에 대한 온디맨드 요청 정책, robots 정책, 허용 요청 빈도를 확인한다. 접근 조건이 불분명하면 제작자가 허용하는 제공 경로를 문의하고, 그동안 작품 카드에는 출처 링크를 제공한다.
- [x] **권리와 검색 범위 등록.** 영화 자체의 CC0 고지와 전사 TXT의 CC BY-SA 3.0 고지를 각각 기록한다. 첫 공개 범위는 사람이 확인한 일반 대화 구간으로 한정한다. 노래 가사와 권리 미확인 구간은 제외한다. [영화 라이선스와 음악 예외](https://www.sitasingstheblues.com/license.html) · [전사본 라이선스 조건](https://creativecommons.org/licenses/by-sa/3.0/deed.ko)
- [x] **온디맨드 검색 연결.** 작품·언어·판본·출처 URL과 확인한 구간 식별자를 등록한다. 사용자가 작품과 뜻을 확정하면 허용된 경로에서 원문과 단어의 의미를 대조해 최대 5개를 표시한다. 전문은 저장소나 검색 인덱스에 적재하지 않는다. 결과 유형은 ‘영어 대사 전사’로 표시하고, 검증한 대화 흐름을 장면 맥락으로 설명한다.
- [x] **공개 전 통과 기준.** `hire → 고용하다`로 검색하면 원문에서 확인한 고용 제안 대사가 나오고, `hire → 빌리다`에서는 그 대사가 제외되어야 한다. 가사 구간도 결과에서 제외되어야 한다. 결과 카드 → 학습장 자동 기록 → 단어장 수동 저장 → 내보내기·복사 전 과정에서 작품명·저작자·출처·라이선스 링크를 확인한다. 한국어 번역에는 번역 사실과 동일한 라이선스를 표시한다.

### 병행할 드라마 한 회차의 권리 문의

- [ ] 《가십걸》(2007) 시즌 1 제1화를 첫 문의 대상으로 삼는다. Warner Bros. 라이선싱 창구에서 **대사 텍스트를 허가할 담당자와 공식 전사 제공 경로**를 안내받는다. 기존 영문 문의 초안의 ‘로컬 프로토타입’을 공개 Vercel 웹앱의 실제 주소와 이용 방식으로 고쳐 사용한다. [공식 문의 양식](https://static-wbd-cdn.wbd.com/s3_assets/wp-content/uploads/2024/04/LICENSING-SUBMISSION-FORM-2024-WBD.pdf) · [문의 초안](permissions.md)
- [ ] 해당 회차의 자동 검색, 짧은 발췌 표시, 한국어 번역, 학습장·단어장의 기기 저장, 복사·내보내기 권한과 기간·지역을 항목별로 서면 확인한다. Forever Dreaming 전사본을 이용할 경우 사이트 운영자의 자동 접근 허가도 별도로 확인한다. 승인된 회차와 기능만 활성화하고, 저장이 제한된 예문은 허용된 출처 링크와 상태로 기록한다. [Forever Dreaming 이용 정책](https://transcripts.foreverdreaming.org/copyright)

## Ownership
Root: scaffold/config, frontend/src/types.ts api.ts storage.ts export.ts and unit tests, scripts tooling, integration/browser tests and fixes.
UI agent: frontend/src/App.tsx, components/*, styles.css. Use exported API/storage signatures provided by root. No edits package configs.
Backend agent: backend/models.py domain/* adapters/* main.py and tests/test_domain.py. Catalog agent owns catalog.py. /api/catalog call catalog.list_catalog(...); /api/sources merge catalog.sources_payload(); domain search call catalog.get_work(id,mode).
Catalog agent: backend/catalog.py, data/sources.json, data/catalog.json, data/coverage.json, scripts/import_catalog.py, docs/sources.md, README.md. Do not edit domain/backend models or configs. Catalog reads demo works from backend/domain/demo.py via get_demo_works() (returns list[dict]). Implement get_work(work_id,mode) -> dict|None; list_catalog(mode,language,q='',media_type='',country='',status='',cursor='',limit=24)->dict; sources_payload()->dict; all fields per above.
