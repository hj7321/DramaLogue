# DramaLogue implementation contract

Local-only approved MVP. Project files, dependencies and artifacts must stay under D:/dramalogue. No paid API calls, no secret inspection/reuse, no transcript crawling. Python3.11 FastAPI + React TS Vite. All JSON uses snake_case. All textual source content is untrusted plain text.

## Shared API
- GET /api/health -> {status:'ok', version:'0.1.0'}
- GET /api/catalog?mode=real|demo&language=en|ja|ko&q=&media_type=&country=&status=&cursor=&limit=24 -> {items:Work[],next_cursor:string|null,total:number,coverage:CatalogCoverage[]}
- GET /api/sources -> {sources:Source[],coverage:CatalogCoverage[],providers:{search_enabled:boolean,explanation_enabled:boolean,dictionaries:Record<string,string>}}
- POST /api/meanings {language,words:string[],mode} -> {items:[{word,candidates:[{id,definition,language,source,source_url}],status:'available'|'unconnected'|'not_found'}]}
- POST /api/search {mode,language,explanation_language:'ko',work_ids:string[],term:{id,word,meaning,confirmed:true}} -> SearchResult. Server requires confirmed===true, nonblank meaning, 1+ matching works. Real mode rights-blocked returns status blocked with links, never fabricated quotes/fallback. HTTP validation errors 422, source failures represented in status.

Work = {id,title,original_title:string|null,aliases:string[],media_type:'live_action_series'|'anime_series'|'film'|'other',countries:string[],original_language:'en'|'ja'|'ko'|null,text_languages:string[],year:number|null,source_id,source_url,status:'metadata_only'|'text_listed'|'original_verified'|'rights_blocked'|'demo',verified_episode_count:number|null,declared_episode_count:number|null,is_demo:boolean,provenance:Record<string,string>,assets?:TextAsset[]}
TextAsset = {id,work_id,source_id,language:string|null,kind:'screenplay'|'transcript'|'subtitle'|'translated_subtitle'|'dub'|'demo',season:number|null,episode:number|null,episode_title:string|null,edition:string|null,has_timecodes:boolean,accuracy:string,source_url,rights:Rights}
Rights = {auto_access:boolean,display_excerpt:boolean,translate:boolean,send_to_llm:boolean,persist_text:boolean,retain_url:boolean,export_text:boolean,expires_at:string|null,evidence_url:string|null,note:string}
Source = {id,name,url,terms_url:string|null,robots_status,access_status,reuse_status,note,checked_at,rights:Rights}
CatalogCoverage = {source_id,scope,status:'not_connected'|'partial'|'complete_for_scope'|'blocked'|'demo',imported_count:number,checked_at:string|null,note}
Example = {id,work_id:string|null,work_title,original_title:string|null,media_type,countries:string[],year:number|null,season:number|null,episode:number|null,episode_title:string|null,language,kind,quote,segments:[{text,match:boolean}],match_type:'exact'|'inflected',meaning,explanation,context:string|null,timestamp:string|null,source_id,source_name,source_url,verified_at,verification:'demo'|'source_verified',supplement_type:string|null,rights:Rights,retention_notice?:string}
SearchResult = {term_id,word,meaning,status:'complete'|'no_results'|'blocked'|'partial'|'error',selected_examples:Example[],supplement_examples:Example[],supplement_notice:string|null,links:[{title,url,reason}],issues:string[],searched_work_ids:string[],is_demo:boolean}

Frontend creates SearchSession {id,created_at,mode,language,explanation_language,works:Work[],terms:[{id,word,meaning,confirmed}],results:SearchResult[],status:'running'|'complete'|'partial'|'error'|'interrupted'}. IndexedDB handles persistence and rights sanitization, no browser history uploaded to server.
VocabularyEntry {id,number,language,word,meaning,examples:Example[],created_at,reviewed:boolean}. Manual only, independent copies, merge by normalized language+word+meaning and deduplicate example id; no renumber after deletion.

## UX/fixtures
Initial real mode shows real metadata, no selected favorites. Demo toggle explicit; fictional demo catalog has 3 works per language to exercise ordering. Recommended demo words: en light (빛, 가벼운), run (달리다), hope (희망); ja 光 (빛), 走る (달리다), 希望 (희망); ko 빛 (밝음), 달리다 (뛰어서 가다), 희망 (바라는 마음). Search light/光/빛 in first alphabetical demo work gives 5; run/走る/달리다 gives 1-4; hope/希望/희망 gives 0 selected +3 original fictional supplement examples. Unknown words=>0, no fake coverage. All demo sentences explicitly authored, not attributed to real people/works; supplement types display '명언(데모)'/'격언(데모)' or similarly unmistakable. Tests can exercise particle separately with exact labels. No fabricated timestamps.

## Ownership
Root: scaffold/config, frontend/src/types.ts api.ts storage.ts export.ts and unit tests, scripts tooling, integration/browser tests and fixes.
UI agent: frontend/src/App.tsx, components/*, styles.css. Use exported API/storage signatures provided by root. No edits package configs.
Backend agent: backend/models.py domain/* adapters/* main.py and tests/test_domain.py. Catalog agent owns catalog.py. /api/catalog call catalog.list_catalog(...); /api/sources merge catalog.sources_payload(); domain search call catalog.get_work(id,mode).
Catalog agent: backend/catalog.py, data/sources.json, data/catalog.json, data/coverage.json, scripts/import_catalog.py, docs/sources.md, README.md. Do not edit domain/backend models or configs. Catalog reads demo works from backend/domain/demo.py via get_demo_works() (returns list[dict]). Implement get_work(work_id,mode) -> dict|None; list_catalog(mode,language,q='',media_type='',country='',status='',cursor='',limit=24)->dict; sources_payload()->dict; all fields per above.
