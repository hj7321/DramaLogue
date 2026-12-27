import { translator, useLocale } from '../i18n';
import { useEffect, useId, useRef, type ReactNode } from 'react';
import type {UiLanguage} from '../types';
import { X } from 'lucide-react';

export function SafeLink({ href, children, className }: { href?: string | null; children: ReactNode; className?: string }) {
  let safe = !!href && /^\/api\/demo\/[A-Za-z0-9_-]+$/.test(href);
  if (href && /^https?:\/\//i.test(href)) {
    try { const url = new URL(href); safe = ['http:', 'https:'].includes(url.protocol) && !url.username && !url.password; } catch { safe = false; }
  }
  if (!safe || !href) return <span className={className}>{children}</span>;
  return <a href={href} target="_blank" rel="noopener noreferrer" className={className}>{children}</a>;
}

export function Badge({ children, tone = 'neutral' }: { children: ReactNode; tone?: 'neutral' | 'green' | 'amber' | 'coral' }) {
  return <span className={`badge badge-${tone}`}>{children}</span>;
}

export function EmptyState({ icon, title, children }: { icon: ReactNode; title: string; children: ReactNode }) {
  return <div className="empty-state"><div className="empty-icon" aria-hidden="true">{icon}</div><h3>{title}</h3><div className="empty-description">{children}</div></div>;
}

export function Modal({ title, children, onClose, compact = false, className = '' }: { title: string; children: ReactNode; onClose: () => void; compact?: boolean; className?: string }) {
  const { t } = useLocale();
  const ref = useRef<HTMLDialogElement>(null);
  const id = useId();
  useEffect(() => {
    const dialog = ref.current;
    const previousFocus = document.activeElement;
    const previousOverflow = document.body.style.overflow;
    const previousRootOverflow = document.documentElement.style.overflow;
    document.body.style.overflow = 'hidden';
    document.documentElement.style.overflow = 'hidden';
    if (dialog && !dialog.open) { dialog.showModal(); dialog.querySelector<HTMLElement>('h2')?.focus(); }
    return () => {
      if (dialog?.open) dialog.close();
      document.body.style.overflow = previousOverflow;
      document.documentElement.style.overflow = previousRootOverflow;
      if (previousFocus instanceof HTMLElement && previousFocus.isConnected && !previousFocus.matches(':disabled')) previousFocus.focus({ preventScroll: true });
      else document.querySelector<HTMLElement>('.results-reopen button, #main-content')?.focus({ preventScroll: true });
    };
  }, []);
  return <dialog ref={ref} className={`modal ${compact ? 'modal-compact' : ''} ${className}`} aria-labelledby={id} onCancel={(event) => { event.preventDefault(); onClose(); }} onClick={(event) => { const rect = event.currentTarget.getBoundingClientRect(); if (event.target === event.currentTarget && (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom)) onClose(); }}>
    <div className="modal-heading"><h2 id={id} tabIndex={-1}>{title}</h2><button className="icon-button" onClick={onClose} aria-label={t("닫기")}><X size={20} /></button></div>
    <div className="modal-body">{children}</div>
  </dialog>;
}

export const languageNames: Record<string, string> = { en: '영어', ja: '일본어', ko: '한국어' };
export const mediaNames: Record<string, string> = { live_action_series: '실사 드라마', tv_series: 'TV 시리즈', anime_series: '애니메이션', educational_series: '영어 학습 시리즈', film: '영화', other: '세부 유형 미확인' };
export const statusNames: Record<string, string> = { metadata_only: '목록 정보만', text_listed: '대사 자료 목록 확인', original_verified: '원문 확인 · 권리 별도', rights_blocked: '권리 확인 전', demo: '가상 데모 작품' };
export const countryNames: Record<string, string> = { US: '미국', GB: '영국', JP: '일본', KR: '한국', USA: '미국', UK: '영국', 'United States': '미국', 'United Kingdom': '영국', Japan: '일본', 'South Korea': '한국' };
export function countriesLabel(countries: string[], locale: UiLanguage = 'ko') { const t = translator(locale); return [...new Set(countries.map((country) => t(countryNames[country] ?? (/^Q\d+$/.test(country) ? '추가 제작 지역(출처 참조)' : country))))].join(' · ') || t('제작 지역 미확인'); }
export function formatDate(value: string, locale: UiLanguage = 'ko') {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : new Intl.DateTimeFormat(locale, { month: 'long', day: 'numeric', hour: '2-digit', minute: '2-digit' }).format(date);
}
