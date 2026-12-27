import { useLocale } from '../i18n';
import {useEffect, useRef, useState} from 'react';
import {Check, PencilLine, Plus} from 'lucide-react';
import type {Language, MeaningItem, MeaningSource, SearchTerm} from '../types';
import {SafeLink, languageNames} from './Shared';
import './meaning.css';

export type DraftTerm = SearchTerm & {candidates: MeaningItem['candidates'];dictionary_status:string;dictionary_notice?:string|null};
export function candidateSource(candidate?:MeaningItem['candidates'][number]):MeaningSource|null {
  if(!candidate?.license)return null;
  return {
    kind:candidate.lookup_type==='reviewed'?'reviewed':'dictionary',
    source:candidate.source,source_url:candidate.source_url,license:candidate.license,license_url:candidate.license_url??'',
    original_definition:candidate.definition,modified:false,lemma:candidate.lemma,
  };
}

export function MeaningCredit({source}:{source?:MeaningSource|null}) {
  const { t } = useLocale();
  if(!source)return null;
  const reviewed=source.kind==='reviewed';
  return <p className="dictionary-credit">
    <SafeLink href={source.source_url}>{t(source.source)}</SafeLink>{' · '}<SafeLink href={source.license_url}>{source.license}</SafeLink>
    {source.modified?t(" · 사용자가 풀이 수정"):!reviewed&&t(" · 사전 풀이")}
    {!reviewed&&source.lemma&&t(" · 표제어: {0}", source.lemma)}
  </p>;
}

export default function MeaningField({term,language,disabled,onUpdate}:{term:DraftTerm;language:Language;disabled:boolean;onUpdate:(changes:Partial<DraftTerm>)=>void}){
  const { t } = useLocale();
  const [customOpen,setCustomOpen]=useState(false);
  const [customDraft,setCustomDraft]=useState('');
  const [selectedId,setSelectedId]=useState(term.candidates[0]?.id??null);
  const inputRef=useRef<HTMLInputElement>(null);
  const customButtonRef=useRef<HTMLButtonElement>(null);
  const selected=term.candidates.find(candidate=>candidate.id===selectedId)??term.candidates[0];
  const selectedSource=candidateSource(selected);
  const hasCandidates=term.candidates.length>0;
  const isDemo=selected?.source_url.startsWith('/api/demo/')??false;
  const hasReviewed=term.candidates.some(candidate=>candidate.lookup_type==='reviewed');
  const mixed=hasReviewed&&term.candidates.some(candidate=>candidate.lookup_type!=='reviewed');
  const label=isDemo?t("데모 뜻"):mixed?t("뜻 후보"):hasReviewed?t("작품 문맥 풀이"):t("사전 뜻");

  useEffect(()=>{if(customOpen)inputRef.current?.focus();},[customOpen]);

  function chooseCandidate(candidate:MeaningItem['candidates'][number]){
    setSelectedId(candidate.id);
    setCustomOpen(false);
    onUpdate({meaning:candidate.definition,meaning_source:candidateSource(candidate),confirmed:false});
  }
  function openCustom(){
    setCustomOpen(true);
    onUpdate({meaning:customDraft,meaning_source:null,confirmed:false});
  }
  function cancelCustom(){
    setCustomOpen(false);
    onUpdate({meaning:selected?.definition??'',meaning_source:candidateSource(selected),confirmed:false});
    requestAnimationFrame(()=>customButtonRef.current?.focus());
  }

  return <div className={`meaning-item ${term.confirmed?'meaning-confirmed':''}`}>
    <div className="meaning-word"><strong lang={language}>{term.word}</strong>{term.confirmed&&<span><Check size={12}/>{t("확인 완료")}</span>}</div>
    {hasCandidates?<section className="dictionary-meaning-section" aria-label={`${term.word} · ${label}`}>
      <p className="meaning-section-label">{label}<span>{term.confirmed&&!customOpen?t("선택한 뜻을 확인했어요"):t("카드를 선택해 주세요")}</span></p>
      <div className="meaning-options dictionary-candidates" role="group" aria-label={t("{0} 뜻 후보", term.word)}>
        {term.candidates.map(candidate=>{
          const active=!customOpen&&candidate.id===selected?.id;
          return <button type="button" key={candidate.id} disabled={disabled} aria-pressed={active} className={active?'active':''} onClick={()=>chooseCandidate(candidate)}>
            {mixed&&<small>{candidate.lookup_type==='reviewed'?t("작품 문맥 풀이"):t("사전 뜻")}</small>}
            {candidate.pos&&candidate.pos!=='unknown'&&<small>{t(candidate.pos)}</small>}
            <span className="dictionary-definition-row">
              <span lang={candidate.language}>{candidate.definition}</span>
              {active&&<small className="meaning-choice-state">{term.confirmed?t("확정됨"):t("선택됨")}</small>}
            </span>
            {candidate.lookup_type==='inflected'&&<small>{t("표제어 ")}{candidate.lemma}{t("로 조회")}</small>}
          </button>;
        })}
      </div>
      <p className="dictionary-note">{t("풀이 언어: ")}{t(languageNames[term.candidates[0].language]??term.candidates[0].language)}</p>
      {selectedSource?<MeaningCredit source={selectedSource}/>:<p className="dictionary-note">{selected && t(selected.source)}</p>}
      {term.dictionary_notice&&<p className="dictionary-note">{t(term.dictionary_notice)}</p>}
    </section>:<div className="meaning-unavailable" role="status">
      <p>{term.dictionary_status==='unconnected'?t("사전 정보를 불러오지 못했어요."):t("이 사전에서 한국어 뜻을 찾지 못했어요.")}</p>
      <p>{t("찾으려는 뜻을 직접 입력해 학습을 계속할 수 있어요.")}</p>
    </div>}

    <div className="custom-meaning-section">
      {!customOpen?<>
        {hasCandidates&&<p className="custom-meaning-prompt">{t("찾으려는 뜻이 없나요?")}</p>}
        <button ref={customButtonRef} type="button" className="secondary-button meaning-custom-toggle" disabled={disabled} onClick={openCustom}><PencilLine size={15}/>{t("뜻 직접 입력")}</button>
      </>:<div className="custom-meaning-editor">
        <div className="custom-meaning-heading">
          <label htmlFor={`meaning-${term.id}`}>{t("직접 입력한 뜻")}</label>
          <small className="meaning-choice-state">{term.confirmed?t("확정됨"):t("선택됨")}</small>
          <button type="button" className="custom-meaning-cancel" aria-label={t("직접 입력 취소")} disabled={disabled} onClick={cancelCustom}>{t("취소")}</button>
        </div>
        <input ref={inputRef} id={`meaning-${term.id}`} aria-label={t("{0}의 뜻", term.word)} value={customDraft} maxLength={500} disabled={disabled} placeholder={t("찾으려는 뜻을 한국어로 입력하세요")} onChange={event=>{
          setCustomDraft(event.target.value);
          onUpdate({meaning:event.target.value,meaning_source:null,confirmed:false});
        }}/>
        <p className="custom-meaning-help">{t("직접 입력한 뜻으로 검색합니다.")}</p>
      </div>}
    </div>
    <button className="confirm-meaning" disabled={!term.meaning.trim()||disabled||term.confirmed} onClick={()=>onUpdate({confirmed:true})}>{term.confirmed?<Check size={14}/>:<Plus size={14}/>}{t("이 뜻으로 확인")}</button>
  </div>;
}
