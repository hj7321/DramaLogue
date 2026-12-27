import { selectedWorkName, useLocale } from '../i18n';
import {searchScope} from '../selection';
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

function ExpressionSources({evidence}:{evidence:Recommendation['evidence']}) {
  const {t} = useLocale();
  const sources = new Map<string, {title:string; url:string; examples:Set<string>}>();
  for (const proof of evidence) {
    const key = JSON.stringify([proof.work_id, proof.source_url]);
    const source = sources.get(key) ?? {title:proof.work_title, url:proof.source_url, examples:new Set<string>()};
    source.examples.add(proof.example_id);
    sources.set(key, source);
  }
  return <div className="expression-evidence">
    <span>{t("확인한 작품")}</span>
    {[...sources].map(([key, source]) =>
      <SafeLink key={key} href={source.url}>
        {t(source.title)}{source.examples.size > 1 && ` · ${source.examples.size}${t("개 예문")}`}
      </SafeLink>)}
  </div>;
}

export default function ExpressionExplorer({mode,language,works,hasDraft,onClose,onLearn,onDemo}:{
  mode:Mode;language:Language;works:Work[];hasDraft:boolean;onClose:()=>void;
  onLearn:(items:Recommendation[])=>void;onDemo:()=>void;
}){
  const { t, locale } = useLocale();
  const [difficulty,setDifficulty]=useState<Difficulty>('low');
  const [kind,setKind]=useState<ExpressionKind>('all');
  const [data,setData]=useState<RecommendationResponse|null>(null);
  const [chosen,setChosen]=useState<Recommendation[]>([]);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [retry,setRetry]=useState(0);
  useEffect(()=>{
    const abort=new AbortController();
    setLoading(true);setError('');setData(null);
    const timeout=window.setTimeout(()=>{setError(t("표현을 불러오는 데 시간이 오래 걸리고 있어요. 잠시 후 다시 시도해 주세요."));setLoading(false);abort.abort();},30000);
    getRecommendations({mode,language,explanation_language:mode==='demo'?locale:'ko',...searchScope(works),difficulty,kind},abort.signal)
      .then(response=>{if(!abort.signal.aborted)setData(response);})
      .catch((reason:unknown)=>{if(!abort.signal.aborted)setError(reason instanceof Error?reason.message:t("추천 표현을 불러오지 못했어요."));})
      .finally(()=>{window.clearTimeout(timeout);if(!abort.signal.aborted)setLoading(false);});
    return()=>{window.clearTimeout(timeout);abort.abort();};
  },[mode,language,works,difficulty,kind,retry,t,locale]);
  function toggle(item:Recommendation){
    setChosen(previous=>previous.some(entry=>entry.id===item.id)?previous.filter(entry=>entry.id!==item.id):previous.length<10?[...previous,item]:previous);
  }
  return <Modal title={t("작품 속 표현 둘러보기")} className="expression-modal" onClose={onClose}>
    <div className="expression-intro">
      <span className="expression-kicker"><Layers3 size={14}/>{t(languageNames[language])}{t(" · 선택한 작품 ")}{works.length}{t("개")}</span>
      <h3>{t("익숙한 장면에서,")}<br/><em>{t("오늘 쓸 수 있는 표현으로.")}</em></h3>
      <p>{t("일상에 가까운 단어와 숙어를 골라 보세요.")}<br/>{t("뜻을 확인한 뒤, 문맥 속에서 다시 만나게 됩니다.")}</p>
      <div className="expression-work-list" aria-label={t("추천 대상 작품")}>{works.map(work=><span key={work.id}>{selectedWorkName(work, locale)}</span>)}</div>
    </div>
    <div className="expression-filters">
      <fieldset className="expression-levels"><legend>{t("학습 난이도")}</legend><div>{levels.map(level=><button key={level.value} type="button" aria-pressed={difficulty===level.value} className={difficulty===level.value?'active':''} onClick={()=>setDifficulty(level.value)}><strong>{t(level.label)}</strong><span>{t(level.detail)}</span>{difficulty===level.value&&<Check size={15}/>}</button>)}</div></fieldset>
      <fieldset className="expression-kinds"><legend>{t("표현 종류")}</legend><div>{kinds.map(item=><button key={item.value} type="button" aria-pressed={kind===item.value} onClick={()=>setKind(item.value)}>{t(item.label)}</button>)}</div></fieldset>
    </div>
    <p className="expression-level-note">{t("난이도가 높아져도 일상 표현을 추천해요. 의학·법학 등 전문 용어는 추천 대상에서 제외합니다.")}</p>
    {loading?<div className="expression-loading" role="status"><LoaderCircle size={20} className="spinning"/>{t("선택한 작품의 표현을 확인하고 있어요.")}</div>:error?<div className="expression-empty" role="alert"><p>{error}</p><button className="secondary-button" onClick={()=>setRetry(value=>value+1)}><RefreshCw size={15}/>{t("다시 불러오기")}</button></div>:data&&<>
      <div className={`expression-notice ${data.status==='blocked'?'expression-blocked':''}`} role="status"><strong>{data.status==='blocked'?t("아직 이 작품의 표현을 확인할 수 없어요."):data.is_demo?t("데모 표현 — 실제 드라마 대사 아님"):t("선택한 작품에서 확인한 표현")}</strong>{data.notice.split('\n').map(message => <p key={message}>{t(message)}</p>)}{data.status==='blocked'&&<button className="secondary-button" onClick={onDemo}><Sparkles size={15}/>{t("데모에서 표현 골라보기")}<ArrowRight size={15}/></button>}</div>
      {data.issues.length>0&&<div className="expression-issues">{data.issues.map((issue,index)=><p key={index}>{t(issue)}</p>)}</div>}
      {data.status==='empty'&&<p className="expression-empty">{t("이 조건으로 추천할 수 있는 표현이 아직 없어요. 난이도나 표현 종류를 바꿔 보세요.")}</p>}
      {data.items.length>0&&<>
        <div className="expression-count"><strong>{t("마음에 드는 표현을 골라 주세요")}</strong><span>{data.coverage.returned_count}{t("개 · 여러 개 선택 가능")}</span></div>
        <div className="expression-grid">{data.items.map(item=>{
          const active=chosen.some(entry=>entry.id===item.id);
          return <article className={`expression-card ${active?'is-chosen':''}`} key={item.id}>
            <button className="expression-pick" aria-label={t("{0} — {1} 선택", item.word, data.is_demo ? t(item.meaning) : item.meaning)} aria-pressed={active} disabled={!active&&chosen.length>=10} onClick={()=>toggle(item)}>
              <span className="expression-card-meta"><span>{item.kind==='idiom'?t("숙어"):t("단어")}{t(" · 난이도 ")}{t(levels.find(level=>level.value===item.difficulty)?.label ?? '')}</span><span className="expression-check" aria-hidden="true">{active&&<Check size={13}/>}</span></span>
              <strong lang={language}>{item.word}</strong><span className="expression-meaning">{data.is_demo ? t(item.meaning) : item.meaning}</span>
              <span className="expression-use">{t(item.everyday_reason)}</span>
            </button>
            <ExpressionSources evidence={item.evidence}/>
            <details className="expression-reason"><summary>{t("추천·난이도 근거")}<ChevronRight size={13}/></summary><p>{t(item.difficulty_reason)}</p>{item.reference?.cefr_levels.length? <p><SafeLink href={item.reference.cefr_source_url}>{t("CEFR-J 표제어 참고: ")}{item.reference.cefr_entries?.map(entry=>`${entry.level} (${entry.pos})`).join(' / ') || item.reference.cefr_levels.join(' / ')}</SafeLink><br/>{t(item.reference.cefr_note ?? '')}</p>:null}{item.frequency&&<p><SafeLink href={item.frequency.source_url}>{t("wordfreq 빈도 ")}{item.frequency.zipf.toFixed(2)} (Zipf)</SafeLink><br/>{t("원 자료의 표제어 빈도이며, 작품 내 빈도나 공식 난이도 점수가 아닙니다. 미등재 형태는 추정하지 않습니다.")}</p>}</details>
          </article>;
        })}</div>
      </>}
      {data.status!=='blocked'&&<details className="expression-method"><summary>{t("어떤 기준으로 추천하나요?")}</summary><p>{t(data.method.label)} · {t(data.method.description)}</p><p>{t("확인한 자료 안의 추천 목록입니다. 작품에 등장하는 전체 어휘 목록을 뜻하지 않습니다.")}</p><p>{t("CEFR-J 1.5 · Yukio Tono / Tono Laboratory, TUFS. wordfreq 3.1.1 · Robyn Speer, 데이터 CC BY-SA 4.0. 숙어에는 구성 단어의 빈도·등급을 적용하지 않습니다.")}</p>{data.method.source_urls.map(url=><SafeLink key={url} href={url}>{url.includes('cefr')?t("CEFR-J 어휘 자료"):url.includes('wordfreq')?t("wordfreq 빈도 자료"):t("추천 자료 출처")}</SafeLink>)}</details>}
    </>}
    <div className="expression-selection-bar">
      {chosen.length>0&&<div className="expression-chosen" aria-label={t("고른 표현")}>{chosen.map(item=><button key={item.id} onClick={()=>toggle(item)} aria-label={t("{0} 추천 선택 해제", item.word)}><span lang={language}>{item.word}</span><X size={12}/></button>)}</div>}
      <div className="expression-selection-actions"><div><strong aria-live="polite">{chosen.length}{t("/10개 선택")}</strong><p>{hasDraft?t("입력 중인 단어 목록을 선택한 표현으로 바꿉니다."):t("표현을 고른 뒤에도 뜻은 직접 확인할 수 있어요.")}</p></div><button className="primary-button" disabled={!chosen.length||loading||!!error||data?.status==='blocked'} onClick={()=>onLearn(chosen)}>{t("고른 표현 뜻 확인하기")}<ArrowRight size={16}/></button></div>
    </div>
  </Modal>;
}
