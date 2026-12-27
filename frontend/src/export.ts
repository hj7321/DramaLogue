import type {Example,MeaningSource,SearchSession,UiLanguage,VocabularyEntry} from './types';
import {sanitizeExample,sanitizeSession} from './storage';
import {episodeLabel, selectedWorkName, translator, type Translate} from './i18n';

const languageName:Record<string,string>={en:'영어',ja:'일본어',ko:'한국어'};
const kindName:Record<string,string>={screenplay:'각본',transcript:'전사',subtitle:'자막',translated_subtitle:'번역 자막',dub:'더빙',demo:'창작 데모'};
function md(text:string){return text.replace(/[\\`*_{}[\]<>]/g,'\\$&');}
function mdUrl(url:string){return /^https?:\/\/[^\s<>]+$/i.test(url)?'<'+url+'>':md(url);}
function definitionChange(source:MeaningSource,t:Translate){
  if(source.modified)return t('사용자가 수정함');
  return t(source.kind==='reviewed'?'문맥 풀이 유지':'사전 풀이 유지');
}
function meaningCredit(source:MeaningSource|null|undefined,t:Translate){
  if(!source)return '';
  const reviewed=source.kind==='reviewed';
  return [
    t(reviewed?'풀이 출처':'사전 뜻 출처')+': '+md(t(source.source))+' — '+mdUrl(source.source_url),
    t(reviewed?'풀이 라이선스':'사전 라이선스')+': '+md(source.license)+' — '+mdUrl(source.license_url),
    t('풀이 변경')+': '+definitionChange(source,t),
  ].join('\n\n');
}
function location(example:Example,t:Translate){
  return episodeLabel(example,t)||(example.year===null?t('연도 미확인'):String(example.year));
}
function exampleMarkdown(input:Example,index:number,t:Translate){
  const e=sanitizeExample(input,true);
  const language=t(languageName[e.language]),kind=t(kindName[e.kind]??e.kind);
  const title=md(t(e.work_title));
  const original=e.original_title&&md(e.original_title)!==title?' ('+md(e.original_title)+')':'';
  return [
    '### '+t(e.supplement_type?'외부 보완 예문':'대사')+' '+(index+1)+' ('+language+' · '+kind+')',
    e.verification==='demo'?'**'+t('데모 데이터—실제 드라마 대사 아님')+'**':'',
    e.sense_verified===false?'**'+t('원문 일치 · 뜻 미확인')+'**':'',
    e.quote?'> '+md(e.quote):t(e.retention_notice??'텍스트 보존 없음'),
    e.sense_verified===false?'':t('뜻')+': '+md(e.explanation||e.meaning||t('보존되지 않음')),
    t('출처')+': '+title+original+' — '+md(location(e,t)),
    t('자료 언어/유형')+': '+language+' / '+kind,
    t('제공자')+': '+md(t(e.source_name)),
    e.source_url?t('출처 URL')+': '+e.source_url:t('출처 링크 보존 불가'),
    t('장면 맥락')+': '+md(e.context??t('장면 맥락 정보 없음')),
    e.supplement_type?t('보완 유형')+': '+md(t(e.supplement_type)):'',
    t('권리 안내')+': '+md(t(e.rights.note)),
    e.verification==='source_verified'&&e.rights.evidence_url?t('이용 조건')+': '+e.rights.evidence_url:'',
  ].filter(Boolean).join('\n\n');
}
export function vocabularyMarkdown(entries:VocabularyEntry[],locale:UiLanguage='ko'){
  const t=translator(locale);
  return '# DramaLogue · '+t('나만의 단어장')+'\n\n'+entries.map(entry=>{
    const sections=(supplement:boolean)=>entry.examples.filter(e=>!!e.supplement_type===supplement).map((e,i)=>exampleMarkdown(e,i,t));
    const selected=sections(false),extra=sections(true);
    return [
      '## [ '+t('단어')+' '+entry.number+' ] '+md(entry.word),
      t('학습 언어')+': '+t(languageName[entry.language]),
      t('단어 및 의미')+': '+md(entry.word)+' — '+md(entry.meaning),
      ...(entry.meaning_sources??[]).map(s=>meaningCredit(s,t)),
      t('저장 시각')+': '+entry.created_at,
      t('복습')+': '+t(entry.reviewed?'완료':'미완료'),
      selected.length?'### '+t('선택 작품 예문'):'',...selected,
      extra.length?'### '+t('외부 보완 예문'):'',...extra,
    ].filter(Boolean).join('\n\n');
  }).join('\n\n---\n\n');
}
export function sessionsMarkdown(input:SearchSession[],locale:UiLanguage='ko'){
  const t=translator(locale);
  return '# DramaLogue · '+t('학습장')+'\n\n'+input.map(session=>{
    const s=sanitizeSession(session,true);
    const terms=s.terms.map(term=>{
      const result=s.results.find(r=>r.term_id===term.id);
      return [
        '### '+md(term.word)+' — '+md(term.meaning),meaningCredit(term.meaning_source,t),
        result?t('검색 상태')+': '+result.status:t('결과 미수신'),
        ...(result?.selected_examples??[]).map((e,i)=>exampleMarkdown(e,i,t)),
        t(result?.supplement_notice??''),
        ...(result?.supplement_examples??[]).map((e,i)=>exampleMarkdown(e,i,t)),
        ...(result?.links??[]).map(link=>md(t(link.title))+': '+link.url+' — '+md(t(link.reason))),
        ...(result?.issues??[]).map(issue=>md(t(issue))),
      ].filter(Boolean).join('\n\n');
    });
    return ['## '+s.created_at,t('학습 언어')+': '+t(languageName[s.language])+' · '+t(s.mode==='demo'?'데모':'실제 메타데이터')+' · '+t('상태')+': '+s.status,
      t('선택 작품')+': '+s.works.map(w=>md(t(selectedWorkName(w,locale)))).join(', '),...terms].join('\n\n');
  }).join('\n\n---\n\n');
}
export function sessionsJSON(sessions:SearchSession[]){return JSON.stringify({schema_version:1,exported_at:new Date().toISOString(),sessions:sessions.map(s=>sanitizeSession(s,true))},null,2);}
function csvCell(value:unknown){let text=value==null?'':String(value);if(/^[\s]*[=+@\-\t\r]/.test(text))text="'"+text;return '"'+text.replaceAll('"','""')+'"';}
export function vocabularyCSV(entries:VocabularyEntry[],locale:UiLanguage='ko'){
  const t=translator(locale);
  const creditColumns=entries.some(entry=>entry.meaning_sources?.some(source=>source.kind==='reviewed'))
    ?['풀이 출처','풀이 원문 URL','풀이 라이선스','풀이 라이선스 URL','풀이 변경']
    :['사전 뜻 출처','사전 원문 URL','사전 라이선스','사전 라이선스 URL','사전 풀이 변경'];
  const rows:unknown[][]=[['단어 번호','학습 언어','단어','확정한 뜻','구간','예문','뜻/해설','작품','원제','회차/연도','자료 유형','출처','출처 URL','장면 맥락','데모 여부','복습 완료','저장 시각','보존 안내',...creditColumns,'대사 및 번역 이용 조건','대사 라이선스 URL'].map(heading=>t(heading))];
  for(const entry of entries){
    const sources=entry.meaning_sources??[];
    const prefix=[entry.number,t(languageName[entry.language]),entry.word,entry.meaning];
    const review=[t(entry.reviewed?'완료':'미완료'),entry.created_at];
    const credits=[
      sources.map(source=>t(source.source)).join(' | '),
      ...(['source_url','license','license_url'] as const).map(key=>sources.map(source=>source[key]).join(' | ')),
      sources.map(source=>definitionChange(source,t)).join(' | '),
    ];
    if(!entry.examples.length){
      rows.push([...prefix,t('단어와 뜻'),...Array<string>(10).fill(''),...review,'',...credits,'','']);
    }
    for(const example of entry.examples){
      const e=sanitizeExample(example,true);
      const section=e.sense_verified===false?'원문 일치 · 뜻 미확인':e.supplement_type??'선택 작품';
      rows.push([...prefix,t(section),e.quote,e.explanation,t(e.work_title),e.original_title,location(e,t),t(kindName[e.kind]??e.kind),t(e.source_name),e.source_url,e.context??t('장면 맥락 정보 없음'),t(e.verification==='demo'?'데모 데이터—실제 드라마 대사 아님':'실제'),...review,t(e.retention_notice??''),...credits,t(e.rights.note),e.rights.evidence_url??'']);
    }
  }
  return '\uFEFF'+rows.map(row=>row.map(csvCell).join(',')).join('\r\n');
}
export function downloadText(filename:string,text:string,mime='text/plain'){const url=URL.createObjectURL(new Blob([text],{type:`${mime};charset=utf-8`}));const anchor=document.createElement('a');anchor.href=url;anchor.download=filename;anchor.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
export async function copyText(text:string){if(!navigator.clipboard)throw new Error('이 브라우저에서 복사를 사용할 수 없습니다. 파일 내보내기를 이용해 주세요.');await navigator.clipboard.writeText(text);}
