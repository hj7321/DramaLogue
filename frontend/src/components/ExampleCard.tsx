import { episodeLabel, useLocale } from '../i18n';
import { retentionNotice, rightIsActive } from '../storage';
import { Bookmark, Check, MessageCircle, ExternalLink } from 'lucide-react';
import type { Example } from '../types';
import { Badge, SafeLink, countriesLabel, languageNames, mediaNames } from './Shared';

const kindNames: Record<string, string> = { screenplay: '각본', transcript: '대사 전사', subtitle: '자막', translated_subtitle: '번역 자막', dub: '더빙', demo: '직접 작성한 데모 문장' };

interface SelectedExamplesProps {
  examples: Example[];
  isSaved?: (example: Example) => boolean;
  onSave?: (example: Example) => void;
}

export function SelectedExamples({ examples, isSaved, onSave }: SelectedExamplesProps) {
  const { t } = useLocale();
  if (!examples.length) return null;
  const verified = examples.filter(example => example.sense_verified !== false);
  const matches = examples.filter(example => example.sense_verified === false);
  const cards = (items: Example[], offset = 0) => items.map((example, index) =>
    <ExampleCard key={example.id} example={example} index={index + offset}
      onSave={onSave && (() => onSave(example))} saved={isSaved?.(example)}/>);
  return <div className="example-grid">
    {!!matches.length && !!verified.length && <h4 className="example-group-title">{t("선택한 뜻과 일치 · {0}건", verified.length)}</h4>}
    {cards(verified)}
    {!!matches.length && <>
      <div className="text-match-heading">
        <h4 className="example-group-title">{t("대본에서 찾은 표현 · {0}건", matches.length)}</h4>
        <p>{t("대사에 검색어가 있지만 선택한 뜻으로 쓰였는지는 확인되지 않았어요.")}</p>
      </div>
      {cards(matches, verified.length)}
    </>}
  </div>;
}

export default function ExampleCard({ example, index, saved = false, onSave }: { example: Example; index: number; saved?: boolean; onSave?: () => void }) {
  const { t, locale } = useLocale();
  const isDemo = example.verification === 'demo';
  const textMatch = example.sense_verified === false;
  const episode = episodeLabel(example, t) || (example.year != null ? t("{0}년", example.year) : t("회차·연도 미확인"));
  const sourceOnly = !rightIsActive(example.rights, 'persist_text');
  const saveLabel = sourceOnly
    ? saved ? t("단어·뜻과 출처 저장됨") : t("단어·뜻과 출처 저장")
    : saved ? t("단어장에 저장됨") : t("나만의 단어장에 저장");
  const notice = example.retention_notice || (sourceOnly ? retentionNotice(example) : null);
  return <article className="example-card">
    <div className="example-heading">
      <span className="example-index">{String(index + 1).padStart(2, '0')}</span>
      <div className="example-badges">
        <Badge tone={isDemo || textMatch ? 'amber' : 'green'}>
          {isDemo ? t("데모 · 실제 대사 아님") : textMatch ? t("원문 일치 · 뜻 미확인") : t("출처 원문 확인")}
        </Badge>
        <Badge>{example.match_type === 'exact' ? t("정확 일치") : t("활용형 일치")}</Badge>
      </div>
      {onSave && <button className={`save-button ${saved ? 'is-saved' : ''}`} onClick={onSave} disabled={saved}>{saved ? <Check size={16} /> : <Bookmark size={16} />}<span>{saveLabel}</span></button>}
    </div>
    <p className="text-type">{t(languageNames[example.language] ?? example.language)} · {t(kindNames[example.kind] ?? example.kind)}{example.supplement_type ? ` · ${t(example.supplement_type)}` : ''}</p>
    {example.quote ? <blockquote lang={example.language}>{example.segments?.length ? example.segments.map((segment, i) => segment.match ? <mark key={i}>{segment.text}</mark> : <span key={i}>{segment.text}</span>) : example.quote}</blockquote> : <p className="retention-message">{t(notice || "이 자료는 출처 링크만 보존됩니다.")}</p>}
    {example.explanation && <p className="example-explanation">{locale === 'en' && <small className="translation-label">{example.language === 'ko' ? 'Korean explanation' : 'Korean translation'}</small>}<span lang="ko">{example.explanation}</span></p>}
    {textMatch && example.quote && !example.explanation && !example.context &&
      <p className="translation-label">{t("이 대사의 한국어 번역과 장면 맥락은 아직 준비되지 않았어요.")}</p>}
    {!textMatch && example.meaning && <div className="context-meaning"><span>{t("문맥 속 뜻")}</span><p>{example.meaning}</p></div>}
    {example.quote && (example.context || !textMatch) && <div className="example-context"><MessageCircle size={15} aria-hidden="true"/><p>{example.context ? <><strong>{t("장면 맥락")}</strong> {isDemo ? t(example.context) : example.context}</> : t("장면 맥락 정보 없음")}</p></div>}
    <div className="example-source"><div><strong>{locale === 'en' && isDemo && example.original_title ? example.original_title : t(example.work_title)}</strong>{!(locale === 'en' && isDemo) && example.original_title && example.original_title !== example.work_title && <span lang={example.language}> {example.original_title}</span>}<p>{t(mediaNames[example.media_type] ?? example.media_type)} · {countriesLabel(example.countries, locale)} · {episode}</p></div><SafeLink href={example.source_url} className="source-link"><ExternalLink size={13} />{t(example.source_name)}</SafeLink></div>
    {!isDemo && <p className="rights-note">{t(example.rights.note)} {example.rights.evidence_url && <SafeLink href={example.rights.evidence_url}>{t("이용 조건")}</SafeLink>}</p>}
    {example.quote && notice && <p className="retention-message">{t(notice)}</p>}
  </article>;
}
