import { Bookmark, Check, Clock3, MessageCircle, ExternalLink } from 'lucide-react';
import type { Example } from '../types';
import { Badge, SafeLink, countriesLabel, languageNames, mediaNames } from './Shared';

const kindNames: Record<string, string> = { screenplay: '각본', transcript: '대사 전사', subtitle: '자막', translated_subtitle: '번역 자막', dub: '더빙', demo: '직접 작성한 데모 문장' };

export default function ExampleCard({ example, index, saved = false, onSave }: { example: Example; index: number; saved?: boolean; onSave?: () => void }) {
  const isDemo = example.verification === 'demo';
  const episode = example.season != null || example.episode != null ? [example.season != null ? `시즌 ${example.season}` : null, example.episode != null ? `${example.episode}화` : null].filter(Boolean).join(' · ') : example.year != null ? `${example.year}년` : '회차·연도 미확인';
  return <article className="example-card">
    <div className="example-heading"><span className="example-index">{String(index + 1).padStart(2, '0')}</span><div className="example-badges"><Badge tone={isDemo ? 'amber' : 'green'}>{isDemo ? '데모 · 실제 대사 아님' : '출처 원문 확인'}</Badge><Badge>{example.match_type === 'exact' ? '정확 일치' : '활용형 일치'}</Badge></div>{onSave && <button className={`save-button ${saved ? 'is-saved' : ''}`} onClick={onSave} disabled={saved} aria-label={saved ? '단어장에 저장됨' : example.rights.persist_text ? '나만의 단어장에 저장' : '출처만 단어장에 저장'}>{saved ? <Check size={16} /> : <Bookmark size={16} />}<span>{saved ? '단어장에 저장됨' : example.rights.persist_text ? '나만의 단어장에 저장' : '출처만 단어장에 저장'}</span></button>}</div>
    <p className="text-type">{languageNames[example.language] ?? example.language} · {kindNames[example.kind] ?? example.kind}{example.supplement_type ? ` · ${example.supplement_type}` : ''}</p>
    {example.quote ? <blockquote lang={example.language}>{example.segments?.length ? example.segments.map((segment, i) => segment.match ? <mark key={i}>{segment.text}</mark> : <span key={i}>{segment.text}</span>) : example.quote}</blockquote> : <p className="retention-message">{example.retention_notice || '이 자료는 출처 링크만 보존됩니다.'}</p>}
    {example.explanation && <p className="example-explanation">{example.explanation}</p>}
    {example.meaning && <div className="context-meaning"><span>문맥 속 뜻</span><p>{example.meaning}</p></div>}
    <div className="example-context"><MessageCircle size={15} aria-hidden="true"/><p>{example.context || '장면 맥락 정보 없음'}</p></div>
    <div className="example-source"><div><strong>{example.work_title}</strong>{example.original_title && example.original_title !== example.work_title && <span lang={example.language}> {example.original_title}</span>}<p>{mediaNames[example.media_type] ?? example.media_type} · {countriesLabel(example.countries)} · {episode}{example.episode_title ? ` · ${example.episode_title}` : ''}</p></div><SafeLink href={example.source_url} className="source-link"><ExternalLink size={13} />{example.source_name}</SafeLink></div>
    <div className="example-footnote"><Clock3 size={12} aria-hidden="true"/>{example.timestamp || '타임스탬프 정보 없음'}{example.retention_notice && <span> · {example.retention_notice}</span>}</div>
    {!example.rights.persist_text && <p className="rights-note">권리 제한으로 예문·해설은 보존하지 않고, 허용되는 출처와 상태만 저장합니다.</p>}
  </article>;
}
