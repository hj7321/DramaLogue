import {useEffect,useState} from 'react';
import {ArrowRight,Check,ChevronRight,Layers3,LoaderCircle,RefreshCw,Sparkles,X} from 'lucide-react';
import {getRecommendations} from '../api';
import type {Difficulty,ExpressionKind,Language,Mode,Recommendation,RecommendationResponse,Work} from '../types';
import {Modal,SafeLink,languageNames} from './Shared';
import './expressions.css';

const levels:{value:Difficulty;label:string;detail:string}[]=[
  {value:'low',label:'하',detail:'가볍게 시작'},
  {value:'medium',label:'중',detail:'표현 넓히기'},
  {value:'high',label:'상',detail:'뉘앙스 더하기'},
];
const kinds:{value:ExpressionKind;label:string}[]=[{value:'all',label:'전체'},{value:'word',label:'단어'},{value:'idiom',label:'숙어'}];

export default function ExpressionExplorer({mode,language,works,hasDraft,onClose,onLearn,onDemo}:{
  mode:Mode;language:Language;works:Work[];hasDraft:boolean;onClose:()=>void;
  onLearn:(items:Recommendation[])=>void;onDemo:()=>void;
}){
  const [difficulty,setDifficulty]=useState<Difficulty>('low');
  const [kind,setKind]=useState<ExpressionKind>('all');
  const [data,setData]=useState<RecommendationResponse|null>(null);
  const [chosen,setChosen]=useState<Recommendation[]>([]);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [retry,setRetry]=useState(0);
  const workKey=JSON.stringify(works.map(work=>work.id));
  useEffect(()=>{
    const abort=new AbortController();
    setLoading(true);setError('');setData(null);
    const timeout=window.setTimeout(()=>{setError('표현을 불러오는 데 시간이 오래 걸리고 있어요. 잠시 후 다시 시도해 주세요.');setLoading(false);abort.abort();},30000);
    getRecommendations({mode,language,work_ids:JSON.parse(workKey) as string[],difficulty,kind},abort.signal)
      .then(response=>{if(!abort.signal.aborted)setData(response);})
      .catch((reason:unknown)=>{if(!abort.signal.aborted)setError(reason instanceof Error?reason.message:'추천 표현을 불러오지 못했어요.');})
      .finally(()=>{window.clearTimeout(timeout);if(!abort.signal.aborted)setLoading(false);});
    return()=>{window.clearTimeout(timeout);abort.abort();};
  },[mode,language,workKey,difficulty,kind,retry]);
  function toggle(item:Recommendation){
    setChosen(previous=>previous.some(entry=>entry.id===item.id)?previous.filter(entry=>entry.id!==item.id):previous.length<10?[...previous,item]:previous);
  }
  return <Modal title="작품 속 표현 둘러보기" className="expression-modal" onClose={onClose}>
    <div className="expression-intro">
      <span className="expression-kicker"><Layers3 size={14}/>{languageNames[language]} · 선택한 작품 {works.length}개</span>
      <h3>익숙한 장면에서,<br/><em>오늘 쓸 수 있는 표현으로.</em></h3>
      <p>일상에 가까운 단어와 숙어를 골라 보세요.<br/>뜻을 확인한 뒤, 문맥 속에서 다시 만나게 됩니다.</p>
      <div className="expression-work-list" aria-label="추천 대상 작품">{works.map(work=><span key={work.id}>{work.title}</span>)}</div>
    </div>
    <div className="expression-filters">
      <fieldset className="expression-levels"><legend>학습 난이도</legend><div>{levels.map(level=><button key={level.value} type="button" aria-pressed={difficulty===level.value} className={difficulty===level.value?'active':''} onClick={()=>setDifficulty(level.value)}><strong>{level.label}</strong><span>{level.detail}</span>{difficulty===level.value&&<Check size={15}/>}</button>)}</div></fieldset>
      <fieldset className="expression-kinds"><legend>표현 종류</legend><div>{kinds.map(item=><button key={item.value} type="button" aria-pressed={kind===item.value} onClick={()=>setKind(item.value)}>{item.label}</button>)}</div></fieldset>
    </div>
    <p className="expression-level-note">난이도가 높아져도 일상 표현을 추천해요. 의학·법학 등 전문 용어는 추천 대상에서 제외합니다.</p>
    {loading?<div className="expression-loading" role="status"><LoaderCircle size={20} className="spinning"/>선택한 작품의 표현을 확인하고 있어요.</div>:error?<div className="expression-empty" role="alert"><p>{error}</p><button className="secondary-button" onClick={()=>setRetry(value=>value+1)}><RefreshCw size={15}/>다시 불러오기</button></div>:data&&<>
      <div className={`expression-notice ${data.status==='blocked'?'expression-blocked':''}`} role="status"><strong>{data.status==='blocked'?'아직 이 작품의 표현을 확인할 수 없어요.':data.is_demo?'데모 표현 — 실제 드라마 대사 아님':'선택한 작품에서 확인한 표현'}</strong><p>{data.notice}</p>{data.status==='blocked'&&<button className="secondary-button" onClick={onDemo}><Sparkles size={15}/>데모에서 표현 골라보기<ArrowRight size={15}/></button>}</div>
      {data.issues.length>0&&<div className="expression-issues">{data.issues.map((issue,index)=><p key={index}>{issue}</p>)}</div>}
      {data.status==='empty'&&<p className="expression-empty">이 조건으로 추천할 수 있는 표현이 아직 없어요. 난이도나 표현 종류를 바꿔 보세요.</p>}
      {data.items.length>0&&<>
        <div className="expression-count"><strong>마음에 드는 표현을 골라 주세요</strong><span>{data.coverage.returned_count}개 · 여러 개 선택 가능</span></div>
        <div className="expression-grid">{data.items.map(item=>{
          const active=chosen.some(entry=>entry.id===item.id);
          return <article className={`expression-card ${active?'is-chosen':''}`} key={item.id}>
            <button className="expression-pick" aria-label={`${item.word} — ${item.meaning} 선택`} aria-pressed={active} disabled={!active&&chosen.length>=10} onClick={()=>toggle(item)}>
              <span className="expression-card-meta"><span>{item.kind==='idiom'?'숙어':'단어'} · 난이도 {levels.find(level=>level.value===item.difficulty)?.label}</span><span className="expression-check" aria-hidden="true">{active&&<Check size={13}/>}</span></span>
              <strong lang={language}>{item.word}</strong><span className="expression-meaning">{item.meaning}</span>
              <span className="expression-use">{item.everyday_reason}</span>
            </button>
            <div className="expression-evidence"><span>확인한 작품</span>{item.evidence.map((evidence,index)=><SafeLink key={`${evidence.work_id}-${index}`} href={evidence.source_url}>{evidence.work_title}</SafeLink>)}</div>
            <details className="expression-reason"><summary>추천·난이도 근거<ChevronRight size={13}/></summary><p>{item.difficulty_reason}</p>{item.reference?.cefr_levels.length? <p><SafeLink href={item.reference.cefr_source_url}>CEFR-J 표제어 참고: {item.reference.cefr_entries?.map(entry=>`${entry.level} (${entry.pos})`).join(' / ') || item.reference.cefr_levels.join(' / ')}</SafeLink><br/>{item.reference.cefr_note}</p>:null}{item.frequency&&<p><SafeLink href={item.frequency.source_url}>wordfreq 빈도 {item.frequency.zipf.toFixed(2)} (Zipf)</SafeLink><br/>원 자료의 표제어 빈도이며, 작품 내 빈도나 공식 난이도 점수가 아닙니다. 미등재 형태는 추정하지 않습니다.</p>}</details>
          </article>;
        })}</div>
      </>}
      {data.status!=='blocked'&&<details className="expression-method"><summary>어떤 기준으로 추천하나요?</summary><p>{data.method.label} · {data.method.description}</p><p>확인한 자료 안의 추천 목록입니다. 작품에 등장하는 전체 어휘 목록을 뜻하지 않습니다.</p><p>CEFR-J 1.5 · Yukio Tono / Tono Laboratory, TUFS. wordfreq 3.1.1 · Robyn Speer, 데이터 CC BY-SA 4.0. 숙어에는 구성 단어의 빈도·등급을 적용하지 않습니다.</p>{data.method.source_urls.map(url=><SafeLink key={url} href={url}>{url.includes('cefr')?'CEFR-J 어휘 자료':url.includes('wordfreq')?'wordfreq 빈도 자료':'추천 자료 출처'}</SafeLink>)}</details>}
    </>}
    <div className="expression-selection-bar">
      {chosen.length>0&&<div className="expression-chosen" aria-label="고른 표현">{chosen.map(item=><button key={item.id} onClick={()=>toggle(item)} aria-label={`${item.word} 추천 선택 해제`}><span lang={language}>{item.word}</span><X size={12}/></button>)}</div>}
      <div className="expression-selection-actions"><div><strong aria-live="polite">{chosen.length}/10개 선택</strong><p>{hasDraft?'입력 중인 단어 목록을 선택한 표현으로 바꿉니다.':'표현을 고른 뒤에도 뜻은 직접 확인할 수 있어요.'}</p></div><button className="primary-button" disabled={!chosen.length||loading||!!error||data?.status==='blocked'} onClick={()=>onLearn(chosen)}>고른 표현 뜻 확인하기<ArrowRight size={16}/></button></div>
    </div>
  </Modal>;
}
