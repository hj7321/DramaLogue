import {describe,expect,it} from 'vitest';
import {sessionsJSON,sessionsMarkdown,vocabularyCSV,vocabularyMarkdown} from '../../frontend/src/export';
import type {MeaningSource,VocabularyEntry} from '../../frontend/src/types';
import {example,meaningSource,session} from './fixtures';
const entry:VocabularyEntry={id:'v1',number:7,language:'en',word:'light',meaning:'빛',examples:[example],created_at:'2026-11-17T00:00:00Z',reviewed:false};
describe('Rights-aware exports',()=>{
 it('localizes export headings while preserving the chosen meaning and source text',()=>{
   const text=vocabularyMarkdown([entry],'en');
   expect(text).toContain('[ Word 7 ]');
   expect(text).toContain('light — 빛');
   expect(text).toContain(example.quote);
   expect(vocabularyCSV([entry],'en')).toContain('"Word number","Study language"');
   expect(sessionsMarkdown([session()],'en')).toContain('DramaLogue · History');
 });
 it('omits legacy playback positions from every export while preserving context and record dates',()=>{
   const oldExample={...example,timestamp:'00:14:37'};
   const saved={...entry,examples:[oldExample]};
   const history=session();
   history.results[0].selected_examples=[oldExample];
   const exportsWithDate = [
     [vocabularyMarkdown([saved]), saved.created_at], [vocabularyCSV([saved]), saved.created_at],
     [sessionsMarkdown([history]), history.created_at], [sessionsJSON([history]), history.created_at],
   ];
   for(const [output,date] of exportsWithDate){
     expect(output).not.toMatch(/타임스탬프|"timestamp"|00:14:37/);
     expect(output).toContain('창작 예문');
     expect(output).toContain(date);
   }
 });
 it('carries the transcript and translation credit through all export formats',()=>{
   const excerpt:typeof example={...example,verification:'source_verified',kind:'transcript',
     source_name:'공식 전사',source_url:'https://example.org/transcript',
     rights:{...example.rights,evidence_url:'https://creativecommons.org/licenses/by-sa/3.0/',note:'한국어 번역 DramaLogue · 전사 및 번역 CC BY-SA 3.0'}};
   const saved={...entry,examples:[excerpt]};const journal=session();journal.results[0].selected_examples=[excerpt];
   for(const output of [vocabularyCSV([saved]),vocabularyMarkdown([saved]),sessionsMarkdown([journal]),sessionsJSON([journal])]){
     expect(output).toContain(excerpt.source_url);expect(output).toContain(excerpt.rights.note);
     expect(output).toContain(excerpt.rights.evidence_url);
   }
 });
 it('exports a word without examples and keeps the review and attribution columns aligned',()=>{
  const item={...entry,examples:[],meaning_sources:[meaningSource]};
  const [header,row]=vocabularyCSV([item]).split('\r\n').map(line=>line.split(',').map(cell=>cell.replace(/^\uFEFF?"|"$/g,'')));
  expect(row).toHaveLength(header.length);
  expect(row[header.indexOf('확정한 뜻')]).toBe('빛');
  expect(row[header.indexOf('예문')]).toBe('');
  expect(row[header.indexOf('저장 시각')]).toBe(entry.created_at);
  expect(row[header.indexOf('사전 원문 URL')]).toBe(meaningSource.source_url);
  expect(vocabularyMarkdown([item])).toContain('light — 빛');
 });
 it('retains dictionary source, license and change notices in all export formats',()=>{
  const item={...entry,meaning_sources:[meaningSource]};const value=session();value.terms[0].meaning_source=meaningSource;
  for(const text of [vocabularyMarkdown([item]),vocabularyCSV([item]),sessionsMarkdown([value]),sessionsJSON([value])]){
   expect(text).toContain(meaningSource.source);expect(text).toContain(meaningSource.source_url);expect(text).toContain(meaningSource.license_url);
  }
  expect(vocabularyMarkdown([item])).toContain('사용자가 수정함');expect(vocabularyCSV([item])).toContain('사용자가 수정함');
 });
 it('keeps reviewed meanings distinct from dictionary entries in both export languages',()=>{
  const source:MeaningSource={kind:'reviewed',source:'DramaLogue · 작품 문맥 풀이',
   source_url:'https://www.sitasingstheblues.com/transcript/Sita_transcription.txt',
   license:'CC BY-SA 3.0',license_url:'https://creativecommons.org/licenses/by-sa/3.0/',
   original_definition:'그런데',modified:false,lemma:'by the way'};
  const item={...entry,word:'by the way',meaning:'그런데',meaning_sources:[source],examples:[]};
  const journal=session();
  journal.terms=[{id:'t1',word:item.word,meaning:item.meaning,confirmed:true,meaning_source:source}];
  journal.results=[];
  for(const locale of ['ko','en'] as const){
   for(const text of [vocabularyMarkdown([item],locale),vocabularyCSV([item],locale),sessionsMarkdown([journal],locale)]){
    expect(text).toContain(locale==='ko'?source.source:'DramaLogue · Meaning in context');
    expect(text).toContain(source.source_url);
    expect(text).toContain(source.license_url);
    expect(text).not.toMatch(/사전|dictionary/i);
   }
  }
  expect(JSON.parse(sessionsJSON([journal])).sessions[0].terms[0].meaning_source).toEqual(source);
  const mixed=vocabularyCSV([item,{...entry,examples:[],meaning_sources:[meaningSource]}]);
  expect(mixed).toContain('풀이 원문 URL');
  expect(mixed).toContain(meaningSource.source);
  expect(mixed).toContain(source.source);
 });
 it('exports the numbered word, confirmed sense, source, context and explicit demo label',()=>{const text=vocabularyMarkdown([entry]);for(const value of ['[ 단어 7 ]','학습 언어: 영어','light — 빛','Carry the light.','https://example.org','장면 맥락','실제 드라마 대사 아님'])expect(text).toContain(value);});
 it('keeps chosen and supplemental examples in separate sections',()=>{const text=vocabularyMarkdown([{...entry,examples:[example,{...example,id:'extra',supplement_type:'격언'}]}]);expect(text).toContain('선택 작품 예문');expect(text).toContain('외부 보완 예문');});
 it('never leaks restricted text through Markdown, CSV or JSON exports',()=>{const noExport={...example,rights:{...example.rights,export_text:false}};const item={...entry,examples:[noExport]};expect(vocabularyMarkdown([item])).not.toContain(example.quote);expect(vocabularyCSV([item])).not.toContain(example.quote);const value=session();value.results[0].selected_examples=[noExport];expect(sessionsJSON([value])).not.toContain(example.quote);expect(sessionsMarkdown([value])).not.toContain(example.quote);});
 it.each([[1, 1, 'Welcome!'], [2, 30, 'Dream a Little Dream']] as const)(
  'exports Level %i with its episode title, without inventing a season or keeping the excerpt',(level,episode,episode_title)=>{
   const pilot={...example,source_id:'voa-learning-english',episode,episode_title,work_title:`Let's Learn English - Level ${level}`,
     rights:{...example.rights,persist_text:false,export_text:false}};
   const item={...entry,examples:[pilot]};
   const journal=session();
   journal.results[0].selected_examples=[pilot];
   for(const locale of ['ko','en'] as const){
     for(const text of [vocabularyMarkdown([item],locale),vocabularyCSV([item],locale),sessionsMarkdown([journal],locale)]){
       expect(text).toContain(pilot.work_title);
       expect(text).toContain(locale==='ko'?`${episode}화 · ${episode_title}`:`Episode ${episode} · ${episode_title}`);
       expect(text).toContain(locale==='ko'?'VOA 시범 연동에서는':'The VOA pilot exports');
       expect(text).toContain(pilot.source_url);
       expect(text).not.toMatch(/시즌|Season|Carry the light|빛을 가져가세요|창작 예문/);
     }
   }
   const saved=JSON.parse(sessionsJSON([journal])).sessions[0].results[0].selected_examples[0];
   expect(saved).toMatchObject({episode,season:null,episode_title,quote:'',segments:[],meaning:'',explanation:'',context:null});
 });
 it('escapes CSV formulas, quotes and newlines',()=>{const csv=vocabularyCSV([{...entry,word:'=HYPERLINK("bad")',meaning:'첫 줄\n두 번째 줄'}]);expect(csv).toContain('"\'=HYPERLINK(""bad"")"');expect(csv).toContain('"첫 줄\n두 번째 줄"');expect(csv.startsWith('\uFEFF')).toBe(true);});
});
