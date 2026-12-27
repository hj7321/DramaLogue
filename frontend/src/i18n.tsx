import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import english from './locales/en.json';
import englishSources from './locales/source-en.json';
import {isVoa} from './selection';
import type { TextAsset, UiLanguage, Work } from './types';

const englishMessages: Record<string, string> = {...englishSources, ...english};
const preferenceKey = 'dramalogue.ui';
type Value = string | number | undefined;
export type Translate = (source: string, ...values: Value[]) => string;

export function translator(locale: UiLanguage): Translate {
  return (source, ...values) => {
    let message = source;
    if (locale === 'en' && Object.hasOwn(englishMessages, source)) message = englishMessages[source];
    else if (locale === 'en') {
      const count = source.match(/^연결됨 · 한국어 풀이 · 표제어 ([\d,]+)개 · 부분 사전$/);
      if (count) return `Connected · Korean definitions · ${count[1]} headwords · Partial dictionary`;
      const definitions = source.match(/^뜻 후보 (\d+)개 중 앞의 20개를 표시합니다\./);
      if (definitions) return `Showing the first 20 of ${definitions[1]} meanings. Visit the dictionary for more, or enter your own.`;
    }
    return values.length ? message.replace(/\{(\d+)\}/g, (_, index: string) => String(values[Number(index)] ?? '')) : message;
  };
}

function initialLocale(): UiLanguage {
  const explicit = new URLSearchParams(location.search).get('ui');
  if (explicit === 'en' || explicit === 'ko') return explicit;
  try { return localStorage.getItem(preferenceKey) === 'en' ? 'en' : 'ko'; }
  catch { return 'ko'; }
}

const LocaleContext = createContext<{locale: UiLanguage; t: Translate; setLocale: (next: UiLanguage) => void}>({
  locale: 'ko', t: translator('ko'), setLocale: () => {},
});

export function LocaleProvider({children}: {children: ReactNode}) {
  const [locale, select] = useState(initialLocale);
  const setLocale = useCallback((next: UiLanguage) => {
    const url = new URL(location.href);
    url.searchParams.set('ui', next);
    history.replaceState(history.state, '', url);
    select(next);
  }, []);
  useEffect(() => {
    document.documentElement.lang = locale;
    document.title = locale === 'en' ? 'DramaLogue · Learn a language through scenes' : 'DramaLogue · 장면으로 기억하는 언어';
    try { localStorage.setItem(preferenceKey, locale); } catch { /* The URL still selects the language. */ }
  }, [locale]);
  const value = useMemo(() => ({locale, setLocale, t: translator(locale)}), [locale, setLocale]);
  return <LocaleContext.Provider value={value}>{children}</LocaleContext.Provider>;
}

export function useLocale() { return useContext(LocaleContext); }

export function workName(work: Pick<Work, 'title' | 'original_title' | 'is_demo'>, locale: UiLanguage) {
  return locale === 'en' && work.is_demo && work.original_title ? work.original_title : work.title;
}

export function episodeLabel(asset: Pick<TextAsset, 'season' | 'episode' | 'episode_title'>, t: Translate) {
  return [
    asset.season != null && t('시즌 {0}', asset.season),
    asset.episode != null && t('{0}화', asset.episode),
    asset.episode_title,
  ].filter(Boolean).join(' · ');
}

export function selectedWorkName(work: Work, locale: UiLanguage) {
  const title = workName(work, locale);
  const lesson = isVoa(work) && work.assets?.[0];
  return lesson ? `${title} · ${episodeLabel(lesson, translator(locale))}` : title;
}
