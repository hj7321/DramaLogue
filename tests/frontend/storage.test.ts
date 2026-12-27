import {beforeEach,describe,expect,it} from 'vitest';
import {openDB} from 'idb';
import {clearSessions,deleteSession,deleteVocabulary,listSessions,listVocabulary,recoverInterruptedSessions,rightIsActive,sanitizeExample,saveSession,saveVocabularyExample,saveVocabularyTerm,toggleReviewed} from '../../frontend/src/storage';
import {example,meaningSource,rights,session} from './fixtures';
beforeEach(async()=>{await clearSessions();const db=await openDB('dramalogue',1);await db.clear('vocabulary');await db.clear('settings');db.close();});
describe('Independent learning records',()=>{
  it('saves a confirmed sense on its own and adds a later example to the same entry',async()=>{
    const term={language:'en' as const,word:'light',meaning:'빛',meaning_source:meaningSource};
    const saved=await saveVocabularyTerm(term);
    expect(saved.examples).toEqual([]);
    expect(saved.meaning_sources).toEqual([meaningSource]);
    await toggleReviewed(saved.id);
    await saveVocabularyTerm({...term,word:' LIGHT '});
    await saveVocabularyExample({...term,example});
    expect(await listVocabulary()).toEqual([{...saved,reviewed:true,examples:[example]}]);
  });
  it('keeps dictionary attribution in independent snapshots and deduplicates it',async()=>{
    const value=session();value.terms[0].meaning_source=meaningSource;value.results[0].meaning_source=meaningSource;
    await saveSession(value);
    expect((await listSessions())[0].terms[0].meaning_source).toEqual(meaningSource);
    const input={language:'en' as const,word:'light',meaning:'빛',example,meaning_source:meaningSource};
    await saveVocabularyExample(input);await saveVocabularyExample({...input,meaning_source:{...meaningSource,kind:'dictionary'}});await deleteSession(value.id);
    const entries=await listVocabulary();expect(entries[0].meaning_sources).toEqual([meaningSource]);
    expect(entries[0].examples[0].quote).toBe(example.quote);
  });
  it('shows the latest search for the same normalized word and deletes the grouped history',async()=>{
    const older=session('older');older.created_at='2026-11-01T01:00:00Z';
    const latest=session('latest');latest.created_at='2026-11-02T01:00:00Z';
    latest.terms[0].word=' LIGHT ';latest.terms[0].meaning='가벼운';
    await saveSession(latest);await saveSession(older);
    expect((await listSessions()).map(record=>record.id)).toEqual(['latest']);
    expect(await listVocabulary()).toEqual([]);
    await deleteSession(latest.id);
    expect(await listSessions()).toEqual([]);
  });
  it('keeps different languages, demo modes and batches independent',async()=>{
    const english=session('english');
    const japanese=session('japanese');japanese.language='ja';
    const real=session('real');real.mode='real';
    const batch=session('batch');batch.terms.push({...batch.terms[0],id:'t2',word:'run'});
    for(const record of [english,japanese,real,batch])await saveSession(record);
    expect(await listSessions()).toHaveLength(4);
  });
  it('does not delete explicitly selected examples when history is deleted',async()=>{await saveSession(session());const item=await saveVocabularyExample({language:'en',word:'light',meaning:'빛',example});await deleteSession('s1');expect(await listSessions()).toEqual([]);expect((await listVocabulary())[0].examples[0].quote).toBe(example.quote);await toggleReviewed(item.id);expect((await listVocabulary())[0].reviewed).toBe(true);});
  it('merges identical senses, deduplicates examples, separates senses, never recycles numbers',async()=>{const first=await saveVocabularyExample({language:'en',word:'light',meaning:'빛',example});await saveVocabularyExample({language:'en',word:'LIGHT',meaning:'빛',example});expect((await listVocabulary())[0].examples).toHaveLength(1);const second=await saveVocabularyExample({language:'en',word:'light',meaning:'가벼운',example:{...example,id:'e2'}});expect(second.number).toBe(first.number+1);await deleteVocabulary(second.id);const third=await saveVocabularyExample({language:'ja',word:'光',meaning:'빛',example:{...example,id:'e3',language:'ja'}});expect(third.number).toBe(second.number+1);});
  it('retains no-result and interrupted searches',async()=>{const empty=session();empty.results[0].selected_examples=[];empty.results[0].status='no_results';await saveSession(empty);const pending=session('pending');pending.terms[0].word='run';pending.status='running';pending.results=[];await saveSession(pending);await recoverInterruptedSessions();const loaded=await listSessions();expect(loaded.find(s=>s.id==='pending')?.status).toBe('interrupted');expect(loaded.find(s=>s.id==='s1')?.results[0].status).toBe('no_results');});
});
describe('Persistence permissions',()=>{
  it('removes original and derived text before writing IndexedDB',async()=>{const value=session();value.results[0].selected_examples[0].rights={...rights,persist_text:false};await saveSession(value);const db=await openDB('dramalogue',1);const raw=await db.get('sessions','s1');expect(raw.results[0].selected_examples[0]).toMatchObject({quote:'',segments:[],explanation:'',meaning:'',context:null});expect(raw.terms[0].meaning).toBe('빛');expect(value.results[0].selected_examples[0].quote).toBe(example.quote);db.close();});
  it('removes URLs without explicit retention rights, including candidate links',async()=>{const value=session();value.results[0].links=[{title:'unsafe',url:'https://example.org/no-store',reason:'검증 불가'},{title:'allowed',url:'https://example.org/allowed',reason:'권리 확인',retain_url:true}];value.results[0].selected_examples[0].rights={...rights,retain_url:false};await saveSession(value);const loaded=(await listSessions())[0];expect(loaded.results[0].links).toHaveLength(1);expect(loaded.results[0].selected_examples[0].source_url).toBe('');});
  it('expires stored text when reopened and denies invalid expiry values',async()=>{const value=session();await saveSession(value);const db=await openDB('dramalogue',1);const raw=await db.get('sessions','s1');raw.results[0].selected_examples[0].rights.expires_at='2000-01-01T00:00:00Z';await db.put('sessions',raw);expect((await listSessions())[0].results[0].selected_examples[0].quote).toBe('');expect((await db.get('sessions','s1')).results[0].selected_examples[0].segments).toEqual([]);expect(rightIsActive({...rights,expires_at:'invalid'},'persist_text')).toBe(false);db.close();});
  it('stores a link-only bookmark but rejects an example with no permitted content',async()=>{const restricted={...example,rights:{...rights,persist_text:false}};await saveVocabularyExample({language:'en',word:'light',meaning:'빛',example:restricted});expect((await listVocabulary())[0].examples[0].quote).toBe('');await expect(saveVocabularyExample({language:'en',word:'light',meaning:'가벼운',example:{...restricted,rights:{...restricted.rights,retain_url:false}}})).rejects.toThrow('저장');});
  it('checks export rights separately from storage',()=>{const value={...example,rights:{...rights,export_text:false}};expect(sanitizeExample(value).quote).toBe(example.quote);expect(sanitizeExample(value,true).quote).toBe('');});
});
