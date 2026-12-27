import {openDB,type DBSchema,type IDBPDatabase} from 'idb';
import type {Example,MeaningSource,Rights,SearchSession,VocabularyEntry} from './types';

interface DramaDB extends DBSchema {
  sessions:{key:string;value:SearchSession}; vocabulary:{key:string;value:VocabularyEntry}; settings:{key:string;value:unknown};
}
let database:Promise<IDBPDatabase<DramaDB>>|undefined;
function db(){return database??=openDB<DramaDB>('dramalogue',1,{upgrade(store){store.createObjectStore('sessions',{keyPath:'id'});store.createObjectStore('vocabulary',{keyPath:'id'});store.createObjectStore('settings');}});}
function clone<T>(value:T):T{return structuredClone(value);}
export function rightIsActive(rights:Rights,action:keyof Rights,now=Date.now()):boolean{
  const expiry=rights.expires_at===null?null:Date.parse(rights.expires_at);
  return rights[action]===true&&(expiry===null||(Number.isFinite(expiry)&&expiry>now));
}
export const voaStorageNotice = 'VOA 시범 연동에서는 단어와 뜻, 출처만 저장합니다.';
export function retentionNotice(example:Example,forExport=false){
  if(example.source_id==='voa-learning-english'){
    return forExport?'VOA 시범 연동에서는 단어와 뜻, 출처만 내보냅니다.':voaStorageNotice;
  }
  if(!forExport&&example.quote)return '권리 제한으로 예문·해설은 보존하지 않고, 허용되는 출처와 상태만 저장합니다.';
  return forExport?'이 자료의 텍스트 내보내기가 허용되지 않아 출처와 상태만 포함합니다.':'이 자료의 텍스트 보존이 허용되지 않아 출처와 상태만 저장했습니다.';
}
export function sanitizeExample(input:Example,forExport=false):Example{
  const example=clone(input);
  // Older IndexedDB records may still carry a playback position.
  if ('timestamp' in example) delete example.timestamp;
  const keepText=rightIsActive(example.rights,'persist_text')&&(!forExport||rightIsActive(example.rights,'export_text'));
  if(!keepText){example.quote='';example.segments=[];example.meaning='';example.explanation='';example.context=null;example.retention_notice=retentionNotice(example,forExport);}
  if(!rightIsActive(example.rights,'retain_url')){example.source_url='';example.rights.evidence_url=null;}
  return example;
}
export function sanitizeSession(input:SearchSession,forExport=false):SearchSession{
  const session=clone(input);
  session.results=session.results.map(result=>({...result,selected_examples:result.selected_examples.map(e=>sanitizeExample(e,forExport)),supplement_examples:result.supplement_examples.map(e=>sanitizeExample(e,forExport)),links:result.links.filter(link=>link.retain_url===true)}));
  return session;
}
export async function saveSession(session:SearchSession){await(await db()).put('sessions',sanitizeSession(session));}
function sessionWordKey(session:SearchSession):string{
  const words=[...new Set(session.terms.map(term=>norm(term.word)))].sort();
  return JSON.stringify([session.language,session.mode,words.length?words:session.id]);
}
export async function listSessions(){
  const store=await db();
  const records=await store.getAll('sessions');
  records.sort((a,b)=>b.created_at.localeCompare(a.created_at)||b.id.localeCompare(a.id));
  const seen=new Set<string>();
  const result:SearchSession[]=[];
  for(const original of records){
    const key=sessionWordKey(original);
    if(seen.has(key))continue;
    seen.add(key);
    const clean=sanitizeSession(original);
    if(JSON.stringify(clean)!==JSON.stringify(original))await store.put('sessions',clean);
    result.push(clean);
  }
  return result;
}
export async function recoverInterruptedSessions(){const store=await db();const records=await store.getAll('sessions');for(const record of records){if(record.status==='running')await store.put('sessions',{...sanitizeSession(record),status:'interrupted'});}}
export async function deleteSession(id:string){
  const transaction=(await db()).transaction('sessions','readwrite');
  const records=await transaction.store.getAll();
  const selected=records.find(record=>record.id===id);
  if(selected){
    const key=sessionWordKey(selected);
    for(const record of records){
      if(sessionWordKey(record)===key)await transaction.store.delete(record.id);
    }
  }
  await transaction.done;
}
export async function clearSessions(){await(await db()).clear('sessions');}
export async function listVocabulary(){const store=await db();const entries=await store.getAll('vocabulary');const result:VocabularyEntry[]=[];for(const original of entries){const clean={...original,examples:original.examples.map(e=>sanitizeExample(e))};if(JSON.stringify(clean)!==JSON.stringify(original))await store.put('vocabulary',clean);result.push(clean)}return result.sort((a,b)=>a.number-b.number);}
const norm=(value:string)=>value.normalize('NFKC').trim().toLocaleLowerCase();
export type VocabularyTerm = Pick<VocabularyEntry,'language'|'word'|'meaning'> & {meaning_source?:MeaningSource|null};
export function findVocabularyEntry(entries:VocabularyEntry[],term:VocabularyTerm){
  return entries.find(entry=>entry.language===term.language&&norm(entry.word)===norm(term.word)&&norm(entry.meaning)===norm(term.meaning));
}
export function saveVocabularyExample(input:VocabularyTerm & {example:Example}){
  return saveVocabularyTerm(input,input.example);
}
function meaningSourceKey(source:MeaningSource){
  // Dictionary credits saved before contextual definitions had no kind.
  return JSON.stringify({kind:'dictionary',...source});
}
export async function saveVocabularyTerm(input:VocabularyTerm,inputExample?:Example):Promise<VocabularyEntry>{
  const example=inputExample&&sanitizeExample(inputExample);
  if(example&&!example.quote&&!example.source_url)throw new Error('이 자료는 텍스트와 출처 링크 모두 저장이 허용되지 않습니다.');
  const store=await db();const transaction=store.transaction(['vocabulary','settings'],'readwrite');const vocab=transaction.objectStore('vocabulary');const settings=transaction.objectStore('settings');
  const entries=await vocab.getAll();const existing=findVocabularyEntry(entries,input);
  let entry:VocabularyEntry;
  if(existing){entry={...existing,examples:existing.examples.map(e=>sanitizeExample(e))};}
  else{const last=Number(await settings.get('lastVocabularyNumber')??0);const number=Math.max(last,...entries.map(e=>e.number),0)+1;entry={id:crypto.randomUUID(),number,language:input.language,word:input.word,meaning:input.meaning,examples:[],created_at:new Date().toISOString(),reviewed:false};await settings.put(number,'lastVocabularyNumber');}
  if(example&&!entry.examples.some(e=>e.id===example.id))entry.examples.push(example);
  if(input.meaning_source){const source=clone(input.meaning_source);source.modified=input.meaning!==source.original_definition;const sources=entry.meaning_sources??[];if(!sources.some(previous=>meaningSourceKey(previous)===meaningSourceKey(source)))sources.push(source);entry.meaning_sources=sources;}
  await vocab.put(entry);await transaction.done;return clone(entry);
}
export async function deleteVocabulary(id:string){await(await db()).delete('vocabulary',id);}
export async function toggleReviewed(id:string){const store=await db();const tx=store.transaction('vocabulary','readwrite');const entry=await tx.store.get(id);if(entry)await tx.store.put({...entry,reviewed:!entry.reviewed});await tx.done;}
export async function getPreference<T>(key:string):Promise<T|undefined>{return(await(await db()).get('settings',key)) as T|undefined;}
export async function setPreference<T>(key:string,value:T){await(await db()).put('settings',clone(value),key);}
