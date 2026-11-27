import type {Example,MeaningSource,SearchSession,VocabularyEntry} from './types';
import {sanitizeExample,sanitizeSession} from './storage';
const languageName:Record<string,string>={en:'영어',ja:'일본어',ko:'한국어'};
const kindName:Record<string,string>={screenplay:'각본',transcript:'전사',subtitle:'자막',translated_subtitle:'번역 자막',dub:'더빙',demo:'창작 데모'};
function md(text:string){return text.replace(/[\\`*_{}[\]<>]/g,'\\$&');}
function meaningCredit(source?:MeaningSource|null){return source?`사전 뜻 출처: ${md(source.source)} — ${md(source.source_url)}\n\n사전 라이선스: ${md(source.license)} — ${md(source.license_url)}\n\n풀이 변경: ${source.modified?'사용자가 수정함':'사전 풀이 유지'}`:'';}
function location(example:Example){return example.season!==null||example.episode!==null?`${example.season===null?'시즌 미확인':`시즌 ${example.season}`} · ${example.episode===null?'회차 미확인':`${example.episode}화`}`:example.year===null?'연도 미확인':String(example.year);}
function exampleMarkdown(input:Example,index:number){const e=sanitizeExample(input,true);return [`### ${e.supplement_type?'외부 보완 예문':'대사'} ${index+1} (${languageName[e.language]} · ${kindName[e.kind]??e.kind})`,e.verification==='demo'?'**데모 데이터—실제 드라마 대사 아님**':'',e.quote?`> ${md(e.quote)}`:e.retention_notice??'텍스트 보존 없음',`뜻: ${md(e.explanation||e.meaning||'보존되지 않음')}`,`출처: ${md(e.work_title)}${e.original_title?` (${md(e.original_title)})`:''} — ${location(e)}`,`자료 언어/유형: ${languageName[e.language]} / ${kindName[e.kind]??e.kind}`,`제공자: ${md(e.source_name)}`,e.source_url?`출처 URL: ${e.source_url}`:'출처 링크 보존 불가',`장면 맥락: ${md(e.context??'장면 맥락 정보 없음')}`,`타임스탬프: ${md(e.timestamp??'타임스탬프 정보 없음')}`,e.supplement_type?`보완 유형: ${md(e.supplement_type)}`:'',`권리 안내: ${md(e.rights.note)}`].filter(Boolean).join('\n\n');}
export function vocabularyMarkdown(entries:VocabularyEntry[]){return '# DramaLogue · 나만의 단어장\n\n'+entries.map(entry=>{const selected=entry.examples.filter(e=>!e.supplement_type);const supplements=entry.examples.filter(e=>e.supplement_type);return [`## [ 단어 ${entry.number} ] ${md(entry.word)}`,`학습 언어: ${languageName[entry.language]}`,`단어 및 의미: ${md(entry.word)} — ${md(entry.meaning)}`,...(entry.meaning_sources??[]).map(meaningCredit),`저장 시각: ${entry.created_at}`,`복습: ${entry.reviewed?'완료':'미완료'}`,selected.length?'### 선택 작품 예문':'',...selected.map(exampleMarkdown),supplements.length?'### 외부 보완 예문':'',...supplements.map(exampleMarkdown)].filter(Boolean).join('\n\n');}).join('\n\n---\n\n');}
export function sessionsMarkdown(input:SearchSession[]){return '# DramaLogue · 학습장\n\n'+input.map(session=>{const s=sanitizeSession(session,true);return [`## ${s.created_at}`,`학습 언어: ${languageName[s.language]} · ${s.mode==='demo'?'데모':'실제 메타데이터'} · 상태: ${s.status}`,`선택 작품: ${s.works.map(w=>md(w.title)).join(', ')}`,...s.terms.map(term=>{const result=s.results.find(r=>r.term_id===term.id);return [`### ${md(term.word)} — ${md(term.meaning)}`,meaningCredit(term.meaning_source),result?`검색 상태: ${result.status}`:'결과 미수신',...(result?.selected_examples??[]).map(exampleMarkdown),result?.supplement_notice??'',...(result?.supplement_examples??[]).map(exampleMarkdown),...(result?.links??[]).map(link=>`${md(link.title)}: ${link.url} — ${md(link.reason)}`),...(result?.issues??[]).map(md)].filter(Boolean).join('\n\n');})].join('\n\n')}).join('\n\n---\n\n');}
export function sessionsJSON(sessions:SearchSession[]){return JSON.stringify({schema_version:1,exported_at:new Date().toISOString(),sessions:sessions.map(s=>sanitizeSession(s,true))},null,2);}
function csvCell(value:unknown){let text=value==null?'':String(value);if(/^[\s]*[=+@\-\t\r]/.test(text))text="'"+text;return '"'+text.replaceAll('"','""')+'"';}
export function vocabularyCSV(entries:VocabularyEntry[]){
  const rows:unknown[][]=[['단어 번호','학습 언어','단어','확정한 뜻','구간','예문','뜻/해설','작품','원제','회차/연도','자료 유형','출처','출처 URL','장면 맥락','타임스탬프','데모 여부','복습 완료','저장 시각','보존 안내','사전 뜻 출처','사전 원문 URL','사전 라이선스','사전 라이선스 URL','사전 풀이 변경']];
  for(const entry of entries){
    const sources=entry.meaning_sources??[];
    const prefix=[entry.number,languageName[entry.language],entry.word,entry.meaning];
    const review=[entry.reviewed?'완료':'미완료',entry.created_at];
    const credits=[
      ...(['source','source_url','license','license_url'] as const).map(key=>sources.map(source=>source[key]).join(' | ')),
      sources.map(source=>source.modified?'사용자가 수정함':'사전 풀이 유지').join(' | '),
    ];
    if(!entry.examples.length){
      rows.push([...prefix,'단어와 뜻',...Array<string>(11).fill(''),...review,'',...credits]);
    }
    for(const example of entry.examples){
      const e=sanitizeExample(example,true);
      rows.push([...prefix,e.supplement_type??'선택 작품',e.quote,e.explanation,e.work_title,e.original_title,location(e),kindName[e.kind]??e.kind,e.source_name,e.source_url,e.context??'장면 맥락 정보 없음',e.timestamp??'타임스탬프 정보 없음',e.verification==='demo'?'데모 데이터—실제 드라마 대사 아님':'실제',...review,e.retention_notice??'',...credits]);
    }
  }
  return '\uFEFF'+rows.map(row=>row.map(csvCell).join(',')).join('\r\n');
}
export function downloadText(filename:string,text:string,mime='text/plain'){const url=URL.createObjectURL(new Blob([text],{type:`${mime};charset=utf-8`}));const anchor=document.createElement('a');anchor.href=url;anchor.download=filename;anchor.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
export async function copyText(text:string){if(!navigator.clipboard)throw new Error('이 브라우저에서 복사를 사용할 수 없습니다. 파일 내보내기를 이용해 주세요.');await navigator.clipboard.writeText(text);}
