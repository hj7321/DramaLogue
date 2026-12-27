import { useEffect, useId, useRef, useState } from 'react';
import { ArrowUpRight, Check, ChevronDown, Paintbrush, Plus } from 'lucide-react';
import { useLocale, workName } from '../i18n';
import { isVoa } from '../selection';
import type { Work } from '../types';
import { SafeLink, countriesLabel, languageNames, mediaNames, statusNames } from './Shared';

// Tiles in the decorative landscape sheet stay with the same title across searches.
const scenes: Record<string, number> = {
  'wd:Q102036276': 0, 'wd:Q106440': 1, 'wd:Q107914': 2, 'wd:Q107761': 3,
  'wd:Q102754': 4, 'wd:Q107724': 5, 'wd:Q107894': 6, 'wd:Q106571': 7,
  'wd:Q101245236': 8, 'wd:Q1028206': 9, 'wd:Q109000890': 10, 'wd:Q103474': 11,
};
function scenery(work: Work) {
  const tile = work.is_demo
    ? [12, 13, 11][Number(work.id.slice(-1)) - 1] ?? 12
    : scenes[work.id] ?? Array.from(work.id).reduce((sum, c) => (sum * 31 + c.charCodeAt(0)) % 16, 0);
  return `${(tile % 4) * 100 / 3}% ${Math.floor(tile / 4) * 100 / 3}%`;
}

interface Props {
  work: Work;
  selected: boolean;
  onSelect: () => void;
  disabled: boolean;
}

function IllustrationBadge({ demo }: { demo: boolean }) {
  const { t } = useLocale();
  const tipId = useId();
  const wrapper = useRef<HTMLSpanElement>(null);
  const [mode, setMode] = useState<'preview' | 'pinned' | null>(null);
  const open = mode !== null;

  useEffect(() => {
    if (!open) return;
    const dismissOutside = (event: PointerEvent) => {
      if (!wrapper.current?.contains(event.target as Node)) setMode(null);
    };
    const dismissOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setMode(null);
    };
    document.addEventListener('pointerdown', dismissOutside);
    document.addEventListener('keydown', dismissOnEscape);
    return () => {
      document.removeEventListener('pointerdown', dismissOutside);
      document.removeEventListener('keydown', dismissOnEscape);
    };
  }, [open]);

  return <span className="illustration-hint" ref={wrapper}
    onPointerEnter={event => { if (event.pointerType === 'mouse' && !open) setMode('preview'); }}
    onPointerLeave={event => { if (event.pointerType === 'mouse' && mode === 'preview') setMode(null); }}>
    <button type="button" className="illustration-label" aria-expanded={open} aria-describedby={tipId}
      aria-controls={tipId} onClick={() => setMode(current => current === 'pinned' ? null : 'pinned')}
      onFocus={event => { if (event.currentTarget.matches(':focus-visible')) setMode('preview'); }}
      onBlur={() => setMode(null)}>
      <Paintbrush size={13} aria-hidden="true"/>{t("일러스트")}
    </button>
    <span id={tipId} className="illustration-tip" role="tooltip" hidden={!open}>
      {demo
        ? t("데모용 가상 작품이라 포스터 대신 일러스트를 사용했어요.")
        : t("실제 포스터를 구할 수 없어 일러스트로 대신했어요.")}
    </span>
  </span>;
}

export default function WorkCard({ work, selected, onSelect, disabled }: Props) {
  const { t, locale } = useLocale();
  const [failedImages, setFailedImages] = useState<string[]>([]);
  const [loadedPoster, setLoadedPoster] = useState('');
  const markFailed = (url: string) => setFailedImages(previous => [...previous, url]);
  let imageUrl: string | null = null;
  if (work.image?.url && !work.is_demo) {
    try {
      const parsed = new URL(work.image.url);
      if (parsed.protocol === 'https:' && ['upload.wikimedia.org', 'thumb.wikimedia.org'].includes(parsed.hostname)
        && !parsed.username && !parsed.password && !parsed.port && !failedImages.includes(parsed.href)) imageUrl = parsed.href;
    } catch { /* Keep the existing card artwork for unsupported URLs. */ }
  }

  // Only a title ID can choose a provider image. No searches by potentially ambiguous names.
  const imdbId = !work.is_demo && work.source_id === 'wikidata' && /^wd:Q[1-9]\d*$/.test(work.id)
    && work.imdb_id && /^tt\d{7,10}$/.test(work.imdb_id) ? work.imdb_id : null;
  const remotePoster = imdbId ? `https://images.metahub.space/poster/medium/${imdbId}/img` : null;
  const commonsPoster = work.image?.role === 'poster' ? imageUrl : null;
  const poster = commonsPoster ?? (remotePoster && !failedImages.includes(remotePoster) ? remotePoster : null);
  const title = workName(work, locale);
  const countries = countriesLabel(work.countries, locale);
  const shortRegion = countriesLabel(work.countries.filter(code => !/^Q\d+$/.test(code)), locale);
  const transcript = work.assets?.find(asset => asset.kind === 'transcript' && asset.rights.display_excerpt);
  const lessonCount = isVoa(work) && transcript && work.verified_episode_count;
  return <article className={`work-card ${selected ? 'work-selected' : ''}`}>
    <div className="work-cover">
      <button className="work-selection" onClick={onSelect} disabled={disabled} aria-pressed={selected}
        aria-label={`${title} ${selected ? t("선택 해제") : t("선택")}`}>
        <span className="work-art">
          {poster
            ? <img key={poster} className="work-poster" src={poster} alt={t("{0} 포스터", title)}
                loading="lazy" decoding="async" referrerPolicy="no-referrer" data-loaded={loadedPoster === poster}
                onLoad={() => setLoadedPoster(poster)} onError={() => markFailed(poster)}/>
            : <span aria-hidden="true" className="work-scene" style={{ backgroundPosition: scenery(work) }}>
                <span className="work-art-foot sr-only">{work.is_demo ? 'FICTIONAL WORK' : 'CATALOG RECORD'}</span>
              </span>}
        </span>
        <span className="work-check">{selected ? <Check size={17}/> : <Plus size={18}/>}</span>
        <div className="work-body">
          <h3 className={isVoa(work) ? 'voa-title' : undefined} title={title}>{title}</h3>
          <p className="work-meta" title={work.media_type === 'tv_series' ? t("TV 시리즈로 확인됐으며 실사·애니메이션 세부 유형은 미확인입니다.") : undefined}>
            {t(mediaNames[work.media_type] ?? work.media_type)}{work.year && <span>{work.year}</span>}
            <span>{shortRegion}</span>
          </p>
        </div>
      </button>
      {!poster && <IllustrationBadge demo={work.is_demo}/>}
    </div>
    <details className="work-info">
      <summary>
        <span className={transcript || work.is_demo ? 'available' : ''}>
          {lessonCount ? t("영어 전사 · {0}개 회차", lessonCount) : transcript ? t("영어 전사 · 일부 대사 확인") : t(statusNames[work.status] ?? work.status)}
        </span>
        <ChevronDown size={14}/>
      </summary>
      <p><strong>{title}</strong></p>
      {!!lessonCount && <p>{t("작품을 선택한 뒤 원하는 회차의 대화문 전체에서 단어와 숙어를 찾아보세요.")}</p>}
      {work.original_title && work.original_title !== title && <p lang={work.original_language ?? undefined}>{work.original_title}</p>}
      <p>{work.year ?? t("연도 미확인")} · {countries}</p>
      <div className="work-source-row">
        <span>{t("자료 언어: ")}{work.text_languages.length ? work.text_languages.map(lang => t(languageNames[lang] ?? lang)).join(' · ') : t("미확인")}</span>
        <SafeLink href={work.source_url}>{t("출처")}<ArrowUpRight size={13}/></SafeLink>
      </div>
      {poster && poster === remotePoster && loadedPoster === poster && <div className="work-source-row">
        <SafeLink href={poster}>{t("포스터")} · Metahub<ArrowUpRight size={13}/></SafeLink>
        <SafeLink href={`https://www.imdb.com/title/${imdbId}/`}>IMDb<ArrowUpRight size={13}/></SafeLink>
      </div>}
    </details>
    {!!work.source_links?.length && <details className="work-source-links"><summary>{work.status === 'original_verified' ? t("검토한 원문 출처") : t("대사 출처 목록 · 앱 이용 권한 별도")}</summary>{work.source_links.map((link) => <div key={link.url}><SafeLink href={link.url}>{t(link.title)}</SafeLink><p>{t(link.note)}</p></div>)}</details>}
    {imageUrl && work.image && <details className="work-image-credit">
      <summary>{t("대표 이미지 출처·이용 조건")}</summary>
      {!commonsPoster && <img src={imageUrl} alt={t("{0} 대표 이미지", title)} loading="lazy"
        referrerPolicy="no-referrer" onError={() => markFailed(imageUrl)}/>}
      <p>{work.image.attribution}</p>
      <div><SafeLink href={work.image.source_url}>Wikimedia Commons</SafeLink><SafeLink href={work.image.license_url}>{work.image.license_name}</SafeLink></div>
      <p>{t("비율 유지 · 크기 조정")}</p>
    </details>}
  </article>;
}
