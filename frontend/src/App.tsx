import { selectedWorkName, useLocale, workName, type Translate } from './i18n';
import { useCallback, useEffect, useId, useMemo, useRef, useState } from 'react';
import { ChevronDown, ChevronUp, BookOpen, Bookmark, Check, ChevronRight, CircleHelp, Clock3, Compass, Copy, Download, Info, LayoutGrid, List, ArrowDown, ArrowUp, Clapperboard, Play, Globe2, History, LoaderCircle, Menu, Plus, RefreshCw, Search, Settings2, ShieldCheck, Sparkles, Trash2, X } from 'lucide-react';
import { discoverCatalog, getCatalog, getMeanings, getSources, searchTerm } from './api';
import { clearSessions, deleteSession, deleteVocabulary, getPreference, listSessions, listVocabulary, recoverInterruptedSessions, saveSession, saveVocabularyTerm, setPreference, toggleReviewed, findVocabularyEntry, voaStorageNotice, type VocabularyTerm } from './storage';
import { copyText, downloadText, sessionsJSON, sessionsMarkdown, vocabularyCSV, vocabularyMarkdown } from './export';
import type { CatalogCoverage, DiscoveryResponse, Example, Language, Mode, Recommendation, SearchResult, SearchSession, SourcesResponse, TranscriptScope, VocabularyEntry, Work } from './types';
import ExampleCard, { SelectedExamples } from './components/ExampleCard';
import MeaningField, {candidateSource, MeaningCredit, type DraftTerm} from './components/MeaningField';
import SourceAssets from './components/SourceAssets';
import ExpressionExplorer from './components/ExpressionExplorer';
import { Badge, EmptyState, Modal, SafeLink, formatDate, languageNames } from './components/Shared';
import SceneIntro from './components/SceneIntro';
import WorkCard from './components/WorkCard';
import LessonPicker from './components/LessonPicker';
import { isVoa, searchScope, selectLesson } from './selection';

type VocabularyActions = { entries: VocabularyEntry[]; save: (term: VocabularyTerm, example?: Example) => Promise<void> };

type Page = 'learn' | 'history' | 'vocabulary' | 'sources';
function pageFromURL(): Page {
  const page = new URLSearchParams(window.location.search).get('page');
  return page === 'history' || page === 'vocabulary' || page === 'sources' ? page : 'learn';
}
type LearningPreferences = { mode: Mode; language: Language; selected: Work[] };
const demoWords: Record<Language, string[]> = { en: ['light', 'run', 'hope'], ja: ['光', '走る', '希望'], ko: ['빛', '달리다', '희망'] };
const pageTitles = { history: '차곡차곡 쌓이는 배움', vocabulary: '내가 고른 나의 표현', sources: '믿을 수 있는 학습을 위해' };
const resultLabels: Record<string, string> = { complete: '검색 완료', no_results: '확인된 예문 없음', blocked: '대사 제공 전 권리 확인 필요', partial: '일부 출처 확인 불가', error: '검색 오류', running: '검색 중', interrupted: '중단된 검색' };
function errorMessage(error: unknown) { return error instanceof Error ? error.message : '요청을 처리하지 못했습니다. 잠시 후 다시 시도해 주세요.'; }
function resultCount(result: SearchResult) { return result.selected_examples.length + result.supplement_examples.length; }
function resultSummary(session: SearchSession, t: Translate) {
  const count = session.results.reduce((sum, result) => sum + resultCount(result), 0);
  const hasSources = session.works.some(isVoa) || session.results.some(result => result.selected_examples.some(example => !example.quote));
  return count + (hasSources ? t("개 검색 결과") : t("개 예문"));
}

export default function App() {
  const { t, locale, setLocale } = useLocale();
  const [page, setPage] = useState<Page>(pageFromURL);
  const [mobileMenu, setMobileMenu] = useState(false);
  const headerRef = useRef<HTMLElement>(null);
  const menuButtonRef = useRef<HTMLButtonElement>(null);
  const [sharedDemo] = useState(() => new URLSearchParams(location.search).get('mode') === 'demo');
  const startDemo = useRef(sharedDemo);
  const [mode, setMode] = useState<Mode>(sharedDemo ? 'demo' : 'real');
  const [language, setLanguage] = useState<Language>('en');
  const [query, setQuery] = useState('');
  const [media, setMedia] = useState('');
  const [country, setCountry] = useState('');
  const [catalogStatus, setCatalogStatus] = useState('');
  const [textLanguage, setTextLanguage] = useState('');
  const [listView, setListView] = useState(false);
  const [showGuide, setShowGuide] = useState(false);
  const [catalog, setCatalog] = useState<Work[]>([]);
  const [catalogTotal, setCatalogTotal] = useState(0);
  const [cursor, setCursor] = useState<string | null>(null);
  const [coverage, setCoverage] = useState<CatalogCoverage[]>([]);
  const [catalogLoading, setCatalogLoading] = useState(true);
  const [catalogError, setCatalogError] = useState('');
  const [catalogReload, setCatalogReload] = useState(0);
  const [discovery, setDiscovery] = useState<{ key: string; response: DiscoveryResponse } | null>(null);
  const [discoveryLoading, setDiscoveryLoading] = useState<string | null>(null);
  const discoveryAbort = useRef<AbortController | null>(null);
  const discoveryKey = `${mode}:${language}:${query.trim()}`;
  const activeDiscovery = discovery?.key === discoveryKey ? discovery.response : null;
  const discovering = discoveryLoading === discoveryKey;
  const discoveredWorks = (activeDiscovery?.items ?? []).filter((work) =>
    work.original_language === language && !work.is_demo &&
    (!media || work.media_type === media) && (!country || work.countries.includes(country)) &&
    (!catalogStatus || work.status === catalogStatus) && (!textLanguage || work.text_languages.includes(textLanguage)));
  const visibleCatalog = catalog.filter((work) => !discoveredWorks.some((found) => found.id === work.id));
  const [selected, setSelected] = useState<Work[]>([]);
  const voaSelected = useMemo(() => selected.filter(isVoa), [selected]);
  const [voaSeries, setVoaSeries] = useState<Record<string, Work>>({});
  const [lessonLoadFailed, setLessonLoadFailed] = useState(false);
  const [rawWords, setRawWords] = useState('');
  const explanationLanguage = mode === 'demo' ? locale : 'ko';
  const [terms, setTerms] = useState<DraftTerm[]>([]);
  const [meaningLoading, setMeaningLoading] = useState(false);
  const [searching, setSearching] = useState(false);
  const [activeSession, setActiveSession] = useState<SearchSession | null>(null);
  const [resultsOpen, setResultsOpen] = useState(false);
  const [expressionsOpen, setExpressionsOpen] = useState(false);
  const [sessions, setSessions] = useState<SearchSession[]>([]);
  const [vocabulary, setVocabulary] = useState<VocabularyEntry[]>([]);
  const [storageLoaded, setStorageLoaded] = useState(false);
  const [preferencesLoaded, setPreferencesLoaded] = useState(false);
  const meaningRequest = useRef(0);
  const catalogRequest = useRef(0);
  const [notice, setNotice] = useState('');
  useEffect(() => {
    if (!notice) return;
    const timeout = window.setTimeout(() => setNotice(''), 6000);
    return () => window.clearTimeout(timeout);
  }, [notice]);
  const [error, setError] = useState('');
  const [unsaved, setUnsaved] = useState<SearchSession | null>(null);
  const [sources, setSources] = useState<SourcesResponse | null>(null);
  const [sourcesError, setSourcesError] = useState('');
  const [confirm, setConfirm] = useState<{ title: string; detail: string; action: () => Promise<void> } | null>(null);

  useEffect(() => () => { discoveryAbort.current?.abort(); }, [discoveryKey]);

  const findOnlineWorks = async () => {
    if (mode !== 'real' || !query.trim() || query.trim().length > 120 || discovering) return;
    discoveryAbort.current?.abort();
    const abort = new AbortController();
    discoveryAbort.current = abort;
    const key = discoveryKey;
    setDiscoveryLoading(key); setDiscovery(null);
    try {
      const response = await discoverCatalog(query.trim(), language, abort.signal);
      if (abort.signal.aborted) return;
      setDiscovery({ key, response });
      if (response.items.length) setCatalogReload((value) => value + 1);
    } catch (err) {
      if (!abort.signal.aborted) setDiscovery({ key, response: { items: [], status: 'error', issues: [errorMessage(err)], added_count: 0 } });
    } finally {
      if (discoveryAbort.current === abort) setDiscoveryLoading(null);
    }
  };

  useEffect(() => {
    if (!mobileMenu) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setMobileMenu(false);
        menuButtonRef.current?.focus();
      }
    };
    const onPointerDown = (event: PointerEvent) => {
      if (event.target instanceof Node && !headerRef.current?.contains(event.target)) setMobileMenu(false);
    };
    const desktop = window.matchMedia('(min-width: 821px)');
    const onViewportChange = () => { if (desktop.matches) setMobileMenu(false); };
    document.addEventListener('keydown', onKeyDown);
    document.addEventListener('pointerdown', onPointerDown);
    desktop.addEventListener('change', onViewportChange);
    return () => {
      document.removeEventListener('keydown', onKeyDown);
      document.removeEventListener('pointerdown', onPointerDown);
      desktop.removeEventListener('change', onViewportChange);
    };
  }, [mobileMenu]);

  useEffect(() => {
    let alive = true;
    recoverInterruptedSessions().then(() => Promise.all([listSessions(), listVocabulary(), sharedDemo ? null : getPreference<LearningPreferences>('learning')])).then(([history, words, preferences]) => {
      if (!alive) return;
      setSessions(history); setVocabulary(words); setStorageLoaded(true);
      if (preferences && !sharedDemo && ['real', 'demo'].includes(preferences.mode) && ['en', 'ja', 'ko'].includes(preferences.language)) {
        setMode(preferences.mode); setLanguage(preferences.language);
        setSelected(Array.isArray(preferences.selected) ? preferences.selected.filter((work) => work.original_language === preferences.language && work.is_demo === (preferences.mode === 'demo')) : []);
      }
      setPreferencesLoaded(true);
    }).catch((err: unknown) => { if (alive) { setError(errorMessage(err)); setStorageLoaded(true); setPreferencesLoaded(true); } });
    return () => { alive = false; };
  }, [sharedDemo]);

  useEffect(() => {
    if (!preferencesLoaded || sharedDemo) return;
    setPreference('learning', { mode, language, selected }).catch((err: unknown) => setError(errorMessage(err)));
  }, [mode, language, selected, preferencesLoaded, sharedDemo]);

  // Preferences store one lesson per level. Rebuild both pickers in one
  // catalog request, independently of the current page and filters.
  useEffect(() => {
    const missing = voaSelected.filter(work => !voaSeries[work.id]);
    if (!missing.length || lessonLoadFailed) return;
    const abort = new AbortController();
    getCatalog({mode: 'real', language: 'en', media_type: 'educational_series', q: 'VOA'}, abort.signal).then(data => {
      if (abort.signal.aborted) return;
      const restored: Record<string, Work> = {};
      for (const work of missing) {
        const series = data.items.find(item => item.id === work.id);
        const episode = work.assets?.[0]?.episode ?? 1;
        if (series?.assets?.some(asset => asset.episode === episode)) restored[work.id] = series;
        else setLessonLoadFailed(true);
      }
      setVoaSeries(previous => ({...previous, ...restored}));
      setSelected(works => works.map(work => restored[work.id]
        ? selectLesson(restored[work.id], work.assets?.[0]?.episode ?? 1) : work));
    }).catch(() => { if (!abort.signal.aborted) setLessonLoadFailed(true); });
    return () => abort.abort();
  }, [voaSelected, voaSeries, lessonLoadFailed]);

  useEffect(() => {
    if (!preferencesLoaded) return;
    const requestId = ++catalogRequest.current;
    const abort = new AbortController();
    const timer = window.setTimeout(() => {
      setCatalogLoading(true); setCatalogError('');
      getCatalog({ mode, language, q: query, media_type: media, country, status: catalogStatus, text_language: textLanguage, limit: 24 }, abort.signal).then((data) => {
        if (requestId !== catalogRequest.current || abort.signal.aborted) return;
        setCatalog(data.items); setCatalogTotal(data.total); setCursor(data.next_cursor); setCoverage(data.coverage);
        if (startDemo.current && mode === 'demo' && language === 'en') {
          const first = data.items.find(work => work.id === 'demo-en-1');
          if (first) { setSelected([first]); setRawWords('light'); startDemo.current = false; }
        }
      }).catch((err: unknown) => {
        if (!abort.signal.aborted) { setCatalogError(errorMessage(err)); setCatalog([]); }
      }).finally(() => { if (!abort.signal.aborted) setCatalogLoading(false); });
    }, 180);
    return () => { window.clearTimeout(timer); abort.abort(); };
  }, [mode, language, query, media, country, catalogStatus, textLanguage, catalogReload, preferencesLoaded]);

  const loadSources = useCallback(() => {
    setSourcesError('');
    getSources().then(setSources).catch((err: unknown) => setSourcesError(errorMessage(err)));
  }, []);
  useEffect(() => { loadSources(); }, [loadSources]);

  const notify = useCallback((message: string) => { setNotice(message); setError(''); }, []);
  const refreshStorage = useCallback(async () => {
    const [history, words] = await Promise.all([listSessions(), listVocabulary()]);
    setSessions(history); setVocabulary(words);
  }, []);
  useEffect(() => {
    const onPopState = () => {
      setPage(pageFromURL());
      setMobileMenu(false);
    };
    window.addEventListener('popstate', onPopState);
    return () => window.removeEventListener('popstate', onPopState);
  }, []);

  const navigate = (next: Page) => {
    if (next !== pageFromURL()) {
      const url = new URL(window.location.href);
      if (next === 'learn') url.searchParams.delete('page');
      else url.searchParams.set('page', next);
      window.history.pushState(null, '', url);
    }
    setPage(next);
    setMobileMenu(false);
    window.scrollTo({ top: 0, behavior: 'smooth' });
    document.getElementById('main-content')?.focus({ preventScroll: true });
  };
  const changeLanguage = (next: Language) => {
    if (next === language) return;
    startDemo.current = false;
    const compatible = selected.filter((work) => work.original_language === next);
    if (compatible.length !== selected.length) notify(t("학습 언어가 바뀌어 자료 언어가 맞지 않는 작품 선택을 해제했어요."));
    if (media === 'educational_series') setMedia('');
    ++meaningRequest.current; setMeaningLoading(false);
    setCatalog([]); setLanguage(next); setSelected(compatible); setRawWords(''); setTerms([]); setActiveSession(null); setQuery(''); setCountry(''); setCatalogStatus(''); setTextLanguage('');
  };
  const changeMode = (next: Mode) => {
    if (next === mode) return;
    startDemo.current = false;
    const url = new URL(location.href);
    if (url.searchParams.has('mode')) {
      url.searchParams.delete('mode');
      history.replaceState(history.state, '', url);
    }
    ++meaningRequest.current; setMeaningLoading(false);
    setCatalog([]); setMode(next); setSelected([]); setTerms([]); setRawWords(''); setActiveSession(null); setQuery(''); setCountry(''); setMedia(''); setCatalogStatus(''); setTextLanguage('');
    setNotice(''); setError('');
  };
  const toggleWork = (work: Work) => {
    const removing = selected.some((item) => item.id === work.id);
    if (selected.length >= 20 && !removing) { setError(t("작품은 한 번에 20개까지 선택할 수 있습니다.")); return; }
    if (isVoa(work)) {
      if (!removing) setVoaSeries(previous => ({...previous, [work.id]: work}));
      setLessonLoadFailed(false);
      setActiveSession(null);
    }
    const next = removing ? selected.filter((item) => item.id !== work.id) : [...selected, isVoa(work) ? selectLesson(work) : work];
    // A reviewed definition is specific to the titles sent with the lookup.
    if (mode === 'real') {
      ++meaningRequest.current; setMeaningLoading(false);
      if (removing) {
        const keptSources = new Set(next.flatMap(item => item.assets?.map(asset => asset.source_url) ?? []));
        setTerms(previous => previous.map(term => {
          const candidates = term.candidates.filter(candidate => candidate.lookup_type !== 'reviewed' || keptSources.has(candidate.source_url));
          if (term.candidates.length === candidates.length) return term;
          if (term.meaning_source?.kind !== 'reviewed') return {...term, candidates};
          return {...term, candidates, meaning: candidates[0]?.definition ?? '', meaning_source: candidateSource(candidates[0]), confirmed: false};
        }));
      }
    }
    setSelected(next);
  };
  const changeEpisode = (selectedWork: Work, episode: number) => {
    const series = voaSeries[selectedWork.id];
    if (!series || searching || episode === selectedWork.assets?.[0]?.episode) return;
    ++meaningRequest.current;
    setMeaningLoading(false); setTerms([]); setActiveSession(null);
    setError(''); setNotice('');
    setSelected(works => works.map(work => work.id === selectedWork.id ? selectLesson(series, episode) : work));
  };
  const moveWork = (index: number, direction: number) => setSelected((previous) => {
    const copy = [...previous]; const target = index + direction;
    if (target < 0 || target >= copy.length) return previous;
    [copy[index], copy[target]] = [copy[target], copy[index]];
    return copy;
  });
  const loadMore = async () => {
    if (!cursor) return;
    const requestId = catalogRequest.current;
    setCatalogLoading(true);
    try {
      const data = await getCatalog({ mode, language, q: query, media_type: media, country, status: catalogStatus, text_language: textLanguage, limit: 24, cursor });
      if (requestId !== catalogRequest.current) return;
      setCatalog((items) => [...items, ...data.items.filter((item) => !items.some((existing) => existing.id === item.id))]);
      setCursor(data.next_cursor);
    } catch (err) { if (requestId === catalogRequest.current) setCatalogError(errorMessage(err)); }
    finally { if (requestId === catalogRequest.current) setCatalogLoading(false); }
  };

  const prepareMeanings = async (recommended?: Recommendation[]) => {
    const words = recommended ? recommended.map(item => item.word) : [...new Set(rawWords.split(/[,\n]/).map((word) => word.trim()).filter(Boolean))];
    if (!words.length) { setError(t("학습할 단어를 입력해 주세요.")); return; }
    if (words.length > 10 || words.some((word) => word.length > 80)) { setError(t("한 번에 10개까지, 단어마다 80자 이내로 입력해 주세요.")); return; }
    const requestId = ++meaningRequest.current;
    setMeaningLoading(true); setError(''); setActiveSession(null);
    try {
      const response = await getMeanings(language, words, mode, explanationLanguage, searchScope(selected));
      if (requestId !== meaningRequest.current) return;
      setTerms(words.map((word, index) => {
        const item = response.items.find((entry) => entry.word === word);
        const preferred = recommended?.[index];
        const priority = (candidate: DraftTerm['candidates'][number]) =>
          candidate.id === preferred?.dictionary_candidate_id || candidate.id === preferred?.id ? 2 : Number(candidate.definition === preferred?.meaning);
        const candidates = [...(item?.candidates ?? [])].sort((left, right) => priority(right) - priority(left));
        return { id: crypto.randomUUID(), word, meaning: candidates[0]?.definition ?? '', confirmed: false, meaning_source: candidateSource(candidates[0]), candidates, dictionary_status: item?.status ?? 'unconnected', dictionary_notice: item?.notice };
      }));
      requestAnimationFrame(() => document.querySelector<HTMLElement>('.meaning-section')?.scrollIntoView({block: 'start', behavior: 'smooth'}));
    } catch (err) {
      if (requestId !== meaningRequest.current) return;
      setTerms(words.map((word) => ({ id: crypto.randomUUID(), word, meaning: '', confirmed: false, candidates: [], dictionary_status: 'unconnected' })));
      setError(t("뜻 후보를 불러오지 못했어요. 직접 뜻을 입력하고 확인할 수 있습니다. {0}", errorMessage(err)));
    } finally { if (requestId === meaningRequest.current) setMeaningLoading(false); }
  };
  const updateTerm = (id: string, value: Partial<DraftTerm>) => setTerms((previous) => previous.map((term) => term.id === id ? { ...term, ...value } : term));
  const persist = async (session: SearchSession) => {
    try { await saveSession(session); setUnsaved(null); setSessions(await listSessions()); }
    catch (err) { setUnsaved(session); setError(t("검색 기록을 기기에 저장하지 못했습니다. {0}", errorMessage(err))); }
  };
  const executeSearch = async () => {
    if (!selected.length || !terms.length || terms.some((term) => !term.confirmed || !term.meaning.trim()) || searching) return;
    setSearching(true); setError(''); setNotice(''); setResultsOpen(true);
    let session: SearchSession = { id: crypto.randomUUID(), created_at: new Date().toISOString(), mode, language, explanation_language: explanationLanguage, works: structuredClone(selected), terms: terms.map(({ id, word, meaning, confirmed, meaning_source }) => ({ id, word, meaning, confirmed, meaning_source })), results: [], status: 'running' };
    setActiveSession(session);
    await persist(session);
    for (const term of session.terms) {
      let result: SearchResult;
      try { result = await searchTerm({ mode: session.mode, language: session.language, explanation_language: explanationLanguage, ...searchScope(session.works), term: { ...term, confirmed: true } }); }
      catch (err) { result = { term_id: term.id, word: term.word, meaning: term.meaning, meaning_source: term.meaning_source, status: 'error', selected_examples: [], supplement_examples: [], supplement_notice: null, links: [], issues: [errorMessage(err)], searched_work_ids: session.works.map((work) => work.id), is_demo: session.mode === 'demo' }; }
      session = { ...session, results: [...session.results, result] };
      setActiveSession(session); await persist(session);
    }
    session = { ...session, status: session.results.some((result) => result.status === 'error' || result.status === 'partial') ? 'partial' : 'complete' };
    setActiveSession(session); await persist(session); setSearching(false);
    if (!session.results.some((result) => result.status === 'error')) setNotice(t("검색을 마쳤어요. 권리상 보존 가능한 결과는 학습장에 자동 기록됩니다."));
  };
  const vocabularyActions: VocabularyActions = {
    entries: vocabulary,
    save: async (term, example) => {
      const entry = await saveVocabularyTerm(term, example);
      setVocabulary((entries) => entries.some((item) => item.id === entry.id)
        ? entries.map((item) => item.id === entry.id ? entry : item)
        : [...entries, entry]);
      notify(example && !entry.examples.find((item) => item.id === example.id)?.quote
        ? t("단어와 뜻, 출처 링크를 단어장에 저장했어요.")
        : t("나만의 단어장에 저장했어요."));
    },
  };
  const safeAction = async (action: () => Promise<void>, success?: string) => {
    try { await action(); if (success) notify(success); }
    catch (err) { setError(errorMessage(err)); }
  };

  const jumpTo = (id: string) => {
    const target = document.getElementById(id);
    target?.focus({ preventScroll: true });
    target?.scrollIntoView({ block: 'start' });
  };
  const onlineEnabled = mode === 'real' && sources?.providers.catalog_discovery_enabled !== false;
  const voaAvailable = mode === 'real' && language === 'en' && sources?.providers.voa_configured;
  const filtersActive = media || country || catalogStatus || textLanguage;
  const resetFilters = () => { setMedia(''); setCountry(''); setCatalogStatus(''); setTextLanguage(''); };

  return <div className="app-shell">
    <a className="skip-link" href="#main-content">{t("본문으로 이동")}</a>
    <header ref={headerRef} className={`floating-header ${mobileMenu ? 'menu-open' : ''}`}>
      <button className="brand" aria-label={t("DramaLogue 학습 홈")} onClick={() => navigate('learn')}><img width="34" height="34" alt="" src="/favicon.svg"/><span className="brand-wordmark">DramaLogue</span></button>
      <button ref={menuButtonRef} className="mobile-menu icon-button" onClick={() => setMobileMenu(!mobileMenu)} aria-label={mobileMenu ? t("메뉴 닫기") : t("메뉴 열기")} aria-expanded={mobileMenu} aria-controls="primary-navigation">{mobileMenu ? <X size={23}/> : <Menu size={23}/>}</button>
      <nav id="primary-navigation" aria-label={t("주 메뉴")}>
        <NavItem icon={<Compass size={20}/>} label={t("학습하기")} active={page === 'learn'} onClick={() => navigate('learn')} />
        <NavItem icon={<History size={20}/>} label={t("학습장")} count={sessions.length} active={page === 'history'} onClick={() => navigate('history')} />
        <NavItem icon={<Bookmark size={20}/>} label={t("나만의 단어장")} count={vocabulary.length} active={page === 'vocabulary'} onClick={() => navigate('vocabulary')} />
        <NavItem icon={<Settings2 size={19}/>} label={t("출처 · 설정")} active={page === 'sources'} onClick={() => navigate('sources')} />
      </nav>
      <label className="ui-language"><Globe2 size={16} aria-hidden="true"/>
          <select aria-label="화면 언어 / Interface language" value={locale} onChange={event => setLocale(event.target.value === 'en' ? 'en' : 'ko')}>
            <option value="ko" lang="ko">한국어</option><option value="en" lang="en">English</option>
          </select>
          <ChevronDown size={15} aria-hidden="true"/>
      </label>
    </header>
    <div className="main-shell">
      <main id="main-content" className="main-content" tabIndex={-1}>
        {notice && <div role="status" className="toast toast-success"><Check size={16}/><span>{t(notice)}</span><button className="icon-button" onClick={() => setNotice('')} aria-label={t("알림 닫기")}><X size={15}/></button></div>}
        {error && <div role="alert" className="toast toast-error"><CircleHelp size={17}/><span>{t(error)}</span><button className="icon-button" onClick={() => setError('')} aria-label={t("오류 알림 닫기")}><X size={15}/></button></div>}
        {unsaved && <div className="unsaved-banner" role="alert"><span>{t("현재 검색 기록은 아직 기기에 보존되지 않았습니다.")}</span><button onClick={() => safeAction(async () => { await saveSession(unsaved); setUnsaved(null); await refreshStorage(); }, t("검색 기록을 다시 저장했어요."))}>{t("기록 다시 저장")}</button></div>}
        {page === 'learn' && <>
          <SceneIntro language={language} disabled={searching} onChange={changeLanguage}/>
          <div className="learning-grid">
            <section className={`catalog-section ${listView ? 'list-view' : ''}`} aria-labelledby="catalog-heading">
              <div className="catalog-heading">
                <div className="catalog-title">
                  <h2 id="catalog-heading" tabIndex={-1}>{t("작품 둘러보기")}</h2>
                  <span>{catalogTotal.toLocaleString()}</span>
                  <button className="icon-button" aria-label={t("카탈로그 안내")} aria-expanded={showGuide}
                    aria-controls="catalog-guide" onClick={() => setShowGuide(!showGuide)}><Info size={16}/></button>
                </div>
                <div className="mode-switch" role="group" aria-label={t("데이터 모드")}>
                  <button className={mode === 'real' ? 'active' : ''} aria-pressed={mode === 'real'}
                    disabled={searching} onClick={() => changeMode('real')}><Clapperboard size={15}/>{t("실제 카탈로그")}</button>
                  <button className={mode === 'demo' ? 'active' : ''} aria-pressed={mode === 'demo'}
                    disabled={searching} onClick={() => changeMode('demo')}><Play size={14}/>{t("데모 체험")}</button>
                </div>
              </div>
              <div id="catalog-guide" className="catalog-guide" hidden={!showGuide}>
                <p>{t("여러 작품을 고를 수 있어요. 선택 순서가 검색에 반영됩니다.")}</p>
                <p>{t("작품 포스터는 Wikimedia Commons 또는 Metahub에서 불러옵니다. 포스터를 찾을 수 없으면 창작 일러스트를 표시합니다.")}</p>
                <p>{t("풀이 언어: ")}{t(languageNames[explanationLanguage])}</p>
                {mode === 'real' && <>
                  <p>{t("일부 수입된 작품 목록입니다. 없는 제목은 온라인에서 더 찾아볼 수 있어요. 작품 등록과 대사 제공 권한은 별도입니다.")}</p>
                  <p>{sources?.providers.sita_configured === false ? t("Sita Sings the Blues 공식 전사는 출처 링크로 볼 수 있어요. 이 서버는 자동 검색 연결을 기다리고 있어요.") : t("Sita Sings the Blues에서 hire(고용하다), by the way(그런데), right away(즉시)를 찾아보세요.")}</p>
                  {voaAvailable && <p>{t("VOA 레벨을 하나 또는 둘 다 선택하고 ‘오늘의 학습’에서 레벨별로 회차를 고르세요. 회차를 바꾸면 단어의 뜻을 다시 확인해야 해요.")}</p>}
                  <button className="text-button" disabled={searching} onClick={() => changeMode('demo')}>{t("데모 체험하기")}<ChevronRight size={14}/></button>
                </>}
              </div>
              {voaAvailable && <div className="mode-banner">
                <BookOpen size={17} aria-hidden="true"/>
                <div><strong>VOA · Let's Learn English</strong>
                  <p>{t("Level 1 전 52화와 Level 2 전 30화에서 원하는 회차의 대본 전체를 검색하세요.")}</p>
                </div>
                <button className="text-button" disabled={searching} onClick={() => { resetFilters(); setQuery('VOA'); }}>
                  {t("VOA 작품 찾기")}<ChevronRight size={14} aria-hidden="true"/>
                </button>
              </div>}
              {mode === 'demo' && <div className="mode-banner">
                <Sparkles size={17}/>
                <div><strong>{t("데모 데이터 — 실제 드라마 대사 아님")}</strong>
                  <p>{t("가상 작품과 직접 작성한 문장으로 검색·저장 흐름을 경험합니다. 실제 카탈로그와 분리되어 있어요.")}</p>
                </div>
                <button className="text-button" onClick={() => navigate('sources')}>{t("출처 안내")}</button>
              </div>}
              <div className="search-input">
                <Search size={20} aria-hidden="true"/>
                <input value={query} onChange={event => setQuery(event.target.value)}
                  aria-label={t("작품 검색")} placeholder={t("작품명 또는 원제로 검색")} title={t("한국어 · 영어 · 원어 제목으로 검색")}/>
                {query && <button className="icon-button" onClick={() => setQuery('')} aria-label={t("작품 검색어 지우기")}><X size={16}/></button>}
                {onlineEnabled && <button className="online-search" aria-label={t("온라인 작품 검색")}
                  title={t("Wikidata에서 제목·별칭을 검색합니다. 확인한 작품 정보만 기기 카탈로그에 추가합니다.")}
                  onClick={findOnlineWorks} disabled={!query.trim() || query.trim().length > 120 || discovering || searching}>
                  {discovering ? <LoaderCircle className="spinning" size={16}/> : <Globe2 size={16}/>}
                  <span>{t("온라인 검색")}</span>
                </button>}
              </div>
              {onlineEnabled && !!query.trim() && <p className="discovery-note">
                {query.trim().length > 120 ? t("온라인 검색어는 120자 이내로 입력해 주세요.") : t("Wikidata에서 제목·별칭을 검색합니다. 확인한 작품 정보만 기기 카탈로그에 추가합니다.")}
              </p>}
              <div className="catalog-tools">
                <div className="catalog-filters">
                  <CatalogFilter label={t("매체 유형")} value={media} onChange={setMedia} options={[
                    ['', t("모든 작품 유형"), t("작품 유형")],
                    ['tv_series', t("TV 시리즈 · 세부 유형 미확인"), t("TV 시리즈")],
                    ['live_action_series', t("실사 드라마")],
                    ['anime_series', t("애니메이션")],
                    mode === 'real' && language === 'en' ? ['educational_series', t("영어 학습 시리즈"), t("영어 학습")] : null,
                    ['film', t("영화")],
                    ['other', t("세부 유형 미확인"), t("유형 미확인")],
                  ]}/>
                  <CatalogFilter label={t("제작 지역")} value={country} onChange={setCountry} options={[
                    ['', t("모든 제작 지역"), locale === 'en' ? 'Region' : t("제작 지역")],
                    ['US', t("미국")], ['GB', t("영국")], ['JP', t("일본")], ['KR', t("한국")],
                  ]}/>
                  <CatalogFilter label={t("대사 자료 상태")} value={catalogStatus} onChange={setCatalogStatus} options={[
                    ['', t("모든 자료 상태"), t("자료 상태")],
                    ['metadata_only', t("목록 정보만")],
                    ['text_listed', t("자료 목록 확인"), t("목록 확인")],
                    ['rights_blocked', t("권리 확인 전")],
                    ['original_verified', t("원문 확인")],
                    mode === 'demo' ? ['demo', t("데모 자료")] : null,
                  ]}/>
                  <CatalogFilter label={t("자료 언어")} value={textLanguage} onChange={setTextLanguage} options={[
                    ['', t("모든 자료 언어"), locale === 'en' ? 'Language' : t("자료 언어")],
                    ['en', t("영어 자료"), t("영어")], ['ja', t("일본어 자료"), t("일본어")], ['ko', t("한국어 자료"), t("한국어")],
                  ]}/>
                </div>
                <div className="view-toggle" role="group" aria-label={t("작품 보기 방식")}>
                  <button className="icon-button" aria-label={t("카드 보기")} aria-pressed={!listView} onClick={() => setListView(false)}><LayoutGrid size={18}/></button>
                  <button className="icon-button" aria-label={t("목록 보기")} aria-pressed={listView} onClick={() => setListView(true)}><List size={20}/></button>
                </div>
              </div>
              {filtersActive && <button className="text-button reset-filters" onClick={resetFilters}><RefreshCw size={14}/>{t("필터 초기화")}</button>}
              {!!textLanguage && <p className="catalog-filter-note">{t("자료 언어는 대본·자막의 확인된 언어입니다. 원어만 확인된 작품은 이 필터에서 제외됩니다.")}</p>}
              {discovering && <p className="catalog-discovery-progress" role="status">{t("공개 작품 메타데이터를 확인하고 있어요.")}</p>}
              {activeDiscovery && <section className="catalog-discovery-results" aria-label={t("온라인 작품 검색 결과")}><div className="discovery-summary" role={activeDiscovery.status === 'error' ? 'alert' : 'status'}><strong>{activeDiscovery.status === 'error' ? t("온라인 작품 검색을 완료하지 못했어요.") : activeDiscovery.items.length ? t("온라인에서 {0}개 작품을 확인했어요.", activeDiscovery.items.length) : t("온라인에서도 지원 범위에 맞는 작품을 확인하지 못했어요.")}</strong>{activeDiscovery.status === 'partial' && <p>{t("일부 확인만 완료했습니다. 제공자 오류·제한으로 빠진 결과가 있을 수 있어요.")}</p>}{activeDiscovery.issues.map((issue, index) => <p key={index}>{t(issue)}</p>)}{!!activeDiscovery.items.length && <p>{t("새로 추가 ")}{activeDiscovery.added_count}{t("개 · 현재 필터에 맞는 작품 ")}{discoveredWorks.length}{t("개. 대사 제공 가능 여부는 별도로 확인합니다.")}</p>}</div>{!!discoveredWorks.length && <div className="work-grid">{discoveredWorks.map(work => <WorkCard key={work.id} work={work} selected={selected.some((item) => item.id === work.id)} disabled={searching} onSelect={() => toggleWork(work)}/>)}</div>}<button className="text-button" onClick={() => setDiscovery(null)}>{t("온라인 결과 접기")}</button></section>}
              {catalogError ? <div className="inline-error" role="alert"><p>{t("작품 목록을 불러오지 못했어요.")}</p><span>{t(catalogError)}</span><button className="secondary-button" onClick={() => setCatalogReload((value) => value + 1)}><RefreshCw size={15}/>{t("다시 불러오기")}</button></div> : catalogLoading && !catalog.length ? <div className="catalog-skeleton" aria-label={t("작품 목록 불러오는 중")}>{Array.from({ length: 6 }, (_, index) => <div className="skeleton-card" key={index}/>)}</div> : visibleCatalog.length ? <div className="work-grid">{visibleCatalog.map(work => <WorkCard key={work.id} work={work} selected={selected.some((item) => item.id === work.id)} disabled={searching} onSelect={() => toggleWork(work)}/>)}</div> : !discoveredWorks.length && <EmptyState icon={<Search size={26}/>} title={t("조건에 맞는 작품이 없어요")}>{t("검색어나 필터를 바꿔 보세요. 아직 연결되지 않은 범위일 수 있습니다.")}</EmptyState>}
              {cursor && <button className="load-more secondary-button" disabled={catalogLoading} onClick={loadMore}>{catalogLoading ? <LoaderCircle className="spinning" size={16}/> : <Plus size={16}/>}{t("작품 더 보기")}</button>}
              {!!coverage.length && <details className="coverage-details"><summary>{t("카탈로그 확인 범위 ")}<ChevronRight size={13}/></summary>{coverage.map((item, i) => <p key={`${item.source_id}-${i}`}><strong>{t(item.scope)}</strong> · {item.imported_count.toLocaleString()}{t("개 레코드 · ")}{item.status === 'complete_for_scope' ? t("해당 범위 확인") : item.status === 'demo' ? t("데모") : t("부분 확인 / 미연결")}<span>{t(item.note)}</span></p>)}</details>}
              {!!selected.length && <button className="primary-button study-jump" onClick={() => jumpTo('study')}>
                <BookOpen size={18}/>{t("학습하러 가기")}<span>{selected.length}</span><ArrowDown size={16}/>
              </button>}
            </section>
            <aside id="study" tabIndex={-1} className="learning-panel" aria-label={t("단어 학습 설정")}>
              <div className="learning-panel-scroll">
              <div className="panel-heading">
                <BookOpen size={22}/><h2>{t("오늘의 학습")}</h2>
                <button className="text-button more-titles" onClick={() => jumpTo('catalog-heading')}>
                  {t("작품 더 고르기")}<ArrowUp size={14}/>
                </button>
              </div>
              <div className="selected-section">
                <div className="field-heading"><h3>{t("선택한 작품")}</h3><span>{selected.length} / 20</span></div>
                {selected.length ? <ol className="selected-list">{selected.map((work, index) => <li key={work.id}><span className="selection-number">{index + 1}</span><span className="selected-title">{workName(work, locale)}</span><div className="selection-actions"><button className="icon-button" disabled={index === 0 || searching} onClick={() => moveWork(index, -1)} aria-label={t("{0} 순서 위로", workName(work, locale))}><ChevronUp size={13}/></button><button className="icon-button" disabled={index === selected.length - 1 || searching} onClick={() => moveWork(index, 1)} aria-label={t("{0} 순서 아래로", workName(work, locale))}><ChevronDown size={13}/></button><button className="icon-button" disabled={searching} onClick={() => toggleWork(work)} aria-label={t("{0} 선택 해제", workName(work, locale))}><X size={14}/></button></div></li>)}</ol> : <div className="selection-empty">
                  <Clapperboard size={34} strokeWidth={1.6}/>
                  <strong>{t("작품을 선택해 주세요")}</strong>
                  <p>{t("작품을 20개까지 고를 수 있어요.")}</p>
                </div>}
                {voaSelected.map(work => <LessonPicker key={work.id} series={voaSeries[work.id] ?? work}
                  episode={work.assets?.[0]?.episode ?? 1} disabled={searching || !voaSeries[work.id]}
                  onChange={episode => changeEpisode(work, episode)}/>)}
                {!!voaSelected.length && lessonLoadFailed && <p className="field-help" role="alert">
                  {t("VOA 회차 목록을 불러오지 못했어요.")}{' '}
                  <button className="text-button" onClick={() => setLessonLoadFailed(false)}>{t("다시 불러오기")}</button>
                </p>}
                {!!selected.length && (!voaSelected.length || selected.length > 1) && <p className="field-help">
                  {selected.every(work => work.status === 'metadata_only')
                    ? t("선택한 작품은 목록 정보만 있어요. 단어 뜻을 찾거나 데모에서 예문을 확인해 보세요.")
                    : t("선택한 순서대로 예문을 찾아요.")}
                </p>}
              </div>
              <div className="expression-entry"><button className="expression-entry-button" disabled={!selected.length || searching || meaningLoading} onClick={() => setExpressionsOpen(true)}><Sparkles size={17}/>{t("작품 속 표현 둘러보기")}<ChevronRight size={16}/></button>{!!selected.length && <p className="field-help">{voaSelected.length
                ? t("추천 목록에는 뜻을 검토한 표현만 나와요. 다른 단어와 숙어도 아래에 입력해 보세요.")
                : t("무엇부터 배울지 고민된다면, 난이도별 일상 단어·숙어를 골라 보세요.")}</p>}</div>
              <div className="word-entry"><div className="field-heading"><label htmlFor="word-input">{t("학습할 단어")}</label>
                <span>{t("풀이 언어: ")}{t(languageNames[explanationLanguage])}</span>
              </div><textarea id="word-input" rows={3} value={rawWords} disabled={searching || !selected.length} placeholder={voaSelected.length ? t("예: meet, nice to meet you") : language === 'en' ? t("예: light, run") : language === 'ja' ? t("예: 光, 走る") : t("예: 빛, 달리다")} onChange={(event) => { ++meaningRequest.current; setMeaningLoading(false); setRawWords(event.target.value); setTerms([]); setActiveSession(null); }}/><p className="field-help">
                {!!voaSelected.length && <>{t("선택한 VOA 회차의 공식 대화문 전체에서 단어와 숙어를 찾아요.")}{' '}</>}
                {t("여러 단어는 쉼표나 줄바꿈으로 구분해 주세요.")}
              </p>{mode === 'demo' && <div className="demo-word-chips"><span>{t("체험 단어")}</span>{demoWords[language].map((word) => <button key={word} disabled={searching || !selected.length} onClick={() => { ++meaningRequest.current; setMeaningLoading(false); setRawWords(word); setTerms([]); setActiveSession(null); }}>{word}<Plus size={11}/></button>)}</div>}<button className="secondary-button full-width" disabled={!rawWords.trim() || !selected.length || meaningLoading || searching} onClick={() => prepareMeanings()}>{meaningLoading ? <LoaderCircle className="spinning" size={16}/> : <Search size={15}/>}{t("단어별 뜻 확인하기")}</button></div>
              {terms.length > 0 && <div className="meaning-section"><div className="field-heading"><h3>{t("찾으려는 뜻을 확인해 주세요")}</h3><span>{terms.filter((term) => term.confirmed).length}/{terms.length}</span></div>{terms.map((term) => <MeaningField key={term.id} term={term} language={language} disabled={searching} onUpdate={(changes) => updateTerm(term.id, changes)}/>)}</div>}
              <button className="primary-button search-submit" disabled={!selected.length || !terms.length || terms.some((term) => !term.confirmed || !term.meaning.trim()) || searching || !storageLoaded} onClick={executeSearch}>{searching ? <LoaderCircle className="spinning" size={18}/> : <Sparkles size={17}/>}<span>{searching ? t("출처와 예문을 확인하고 있어요") : t("확정한 뜻으로 검색하기")}</span></button><p className="auto-save-note">{t("검색은 학습장에 자동 기록돼요.")}<br/>{voaSelected.length ? t(voaStorageNotice) : t("단어장에는 직접 저장한 단어와 예문이 담깁니다.")}</p>
              </div>
            </aside>
          </div>
          {activeSession && <section className="results-reopen"><div><strong>{searching ? t("검색을 진행하고 있어요.") : t("검색 결과가 준비되었어요.")}</strong><p>{activeSession.terms.map((term) => term.word).join(' · ')} · {resultSummary(activeSession, t)}{unsaved?.id === activeSession.id ? t(" · 기기 저장을 다시 시도해 주세요.") : t(" · 학습장 자동 기록")}</p></div><button className="secondary-button" onClick={() => setResultsOpen(true)}><BookOpen size={17}/>{t("검색 결과 다시 보기")}</button></section>}
        </>}
        {page === 'history' && <HistoryPage sessions={sessions} onDelete={(session) => setConfirm({ title: t("이 검색 기록을 삭제할까요?"), detail: t("같은 언어와 모드에서 이 단어 조합으로 검색한 기록을 모두 삭제합니다. 단어장에 저장한 항목은 유지됩니다."), action: async () => { await deleteSession(session.id); await refreshStorage(); notify(t("검색 기록을 삭제했어요.")); } })} onDeleteAll={() => setConfirm({ title: t("학습장 기록을 모두 삭제할까요?"), detail: t("이 기기에 보관한 모든 검색 기록을 삭제합니다. 나만의 단어장은 유지됩니다."), action: async () => { await clearSessions(); await refreshStorage(); notify(t("학습장 기록을 모두 삭제했어요.")); } })} vocabularyActions={vocabularyActions} onLearn={() => navigate('learn')}/>}
        {page === 'vocabulary' && <VocabularyPage entries={vocabulary} onDelete={(entry) => setConfirm({ title: t("이 단어장 항목을 삭제할까요?"), detail: t("이 단어와 저장한 예문을 단어장에서 삭제합니다. 학습장 검색 기록은 유지됩니다."), action: async () => { await deleteVocabulary(entry.id); await refreshStorage(); notify(t("단어장 항목을 삭제했어요.")); } })} onReview={(entry) => safeAction(async () => { await toggleReviewed(entry.id); await refreshStorage(); })} onCopy={(entries) => safeAction(() => copyText(vocabularyMarkdown(entries, locale)), t("단어장 내용을 복사했어요."))} onLearn={() => navigate('learn')}/>}
        {page === 'sources' && <><SourcesPage data={sources} error={sourcesError} onRetry={loadSources}/><SourceAssets/></>}
        <footer className="page-footer"><div><strong>{t("한 단어, 한 장면.")}</strong><p>{t("조금씩 넓어지는 나의 언어.")}</p></div><span className="footer-local"><ShieldCheck size={15}/>{t("내 기록은 이 기기에 로컬로 보관됩니다.")}</span><button onClick={() => navigate('sources')}>{t("출처와 데이터 안내")}</button></footer>
      </main>
    </div>
    {expressionsOpen && selected.length > 0 && <ExpressionExplorer key={`${mode}:${language}:${JSON.stringify(searchScope(selected))}`} mode={mode} language={language} works={selected} hasDraft={!!rawWords.trim()} onClose={() => setExpressionsOpen(false)} onLearn={(items) => { setExpressionsOpen(false); setRawWords(items.map(item => item.word).join(', ')); setTerms([]); void prepareMeanings(items); }} onDemo={() => { setExpressionsOpen(false); changeMode('demo'); notify(t("데모 작품을 고른 뒤 작품 속 표현 둘러보기를 눌러 주세요. 실제 작품의 대사가 아닌 직접 작성한 자료입니다.")); }}/>}
    {resultsOpen && activeSession && <Modal title={t("검색 결과")} className="search-results-modal" onClose={() => setResultsOpen(false)}><section className="results-section" aria-labelledby="results-heading"><div className="section-heading"><div><h2 id="results-heading">{t("문맥 속에서 만난 표현")}</h2></div><span className="subtle-count">{resultSummary(activeSession, t)}</span></div><p className="section-description">{activeSession.mode === 'demo' ? t("직접 작성한 데모 문장입니다. 실제 작품의 대사가 아닙니다.") : t("원문과 이용 권한을 확인한 결과만 표시합니다.")}</p>
      {activeSession.works.filter(isVoa).map(work => <p key={work.id} className="detail-works">{selectedWorkName(work, locale)}</p>)}
      <p className="results-save-note">{activeSession.works.some(isVoa) ? t(voaStorageNotice) : t("검색 기록은 학습장에 자동 기록됩니다. 기억하고 싶은 단어와 뜻, 마음에 드는 예문을 나만의 단어장에 직접 저장하세요.")}</p>{error && <p className="search-result-feedback feedback-error" role="alert">{t(error)}</p>}{notice && <p className="search-result-feedback" role="status">{t(notice)}</p>}{activeSession.results.map((result) => <ResultBlock key={result.term_id} result={result} language={activeSession.language} works={activeSession.works} vocabularyActions={vocabularyActions}/>)}{searching && <div className="search-progress" role="status"><LoaderCircle className="spinning" size={20}/><span>{t("단어별로 출처를 확인하고 있습니다. ")}{activeSession.results.length}/{activeSession.terms.length}</span></div>}</section></Modal>}
    {confirm && <Modal title={confirm.title} compact onClose={() => setConfirm(null)}><p className="confirm-description">{confirm.detail}</p><div className="modal-actions"><button className="secondary-button" onClick={() => setConfirm(null)}>{t("취소")}</button><button className="danger-button" onClick={() => { const action = confirm.action; setConfirm(null); void safeAction(action); }}><Trash2 size={15}/>{t("삭제하기")}</button></div></Modal>}
  </div>;
}

type FilterOption = [value: string, label: string, compactLabel?: string];

function CatalogFilter({ label, value, onChange, options }: {
  label: string; value: string; onChange: (value: string) => void; options: (FilterOption | null)[];
}) {
  const selected = options.find(option => option?.[0] === value);
  return <label className="catalog-filter" data-active={!!value}>
    <select aria-label={label} value={value} title={selected?.[1]} onChange={event => onChange(event.target.value)}>
      {options.map(option => option && <option key={option[0]} value={option[0]}>{option[1]}</option>)}
    </select>
    <span aria-hidden="true">{selected?.[2] ?? selected?.[1]}</span>
    <ChevronDown aria-hidden="true" size={16}/>
  </label>;
}

function NavItem({ icon, label, count, active, onClick }: { icon: React.ReactNode; label: string; count?: number; active: boolean; onClick: () => void }) {
  return <button className={`nav-item ${active ? 'nav-active' : ''}`} onClick={onClick} aria-current={active ? 'page' : undefined}>{icon}<span>{label}</span>{!!count && <small>{count}</small>}</button>;
}

function TermSaveButton({term, hasExamples = false, vocabularyActions}: {term: VocabularyTerm; hasExamples?: boolean; vocabularyActions: VocabularyActions}) {
  const { t } = useLocale();
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const saved = !!findVocabularyEntry(vocabularyActions.entries, term);
  async function save() {
    setSaving(true);
    setError('');
    try { await vocabularyActions.save(term); }
    catch (err) { setError(t("단어장에 저장하지 못했습니다. {0}", errorMessage(err))); }
    finally { setSaving(false); }
  }
  return <div className="result-term-save">
    <button type="button" className={`save-button ${saved ? 'is-saved' : ''}`} disabled={saved || saving} onClick={() => void save()}>
      {saved ? <Check size={16}/> : <Bookmark size={16}/>}
      <span>{saved ? t("단어와 뜻 저장됨") : saving ? t("저장 중…") : hasExamples ? t("단어와 뜻만 저장") : t("나만의 단어장에 저장")}</span>
    </button>
    {!hasExamples && !saved && <span>{t("단어와 뜻을 저장할 수 있어요.")}</span>}
    {error && <p className="search-result-feedback feedback-error" role="alert">{t(error)}</p>}
  </div>;
}

function ResultBlock({ result, language, works, vocabularyActions }: { result: SearchResult; language: Language; works: Work[]; vocabularyActions: VocabularyActions }) {
  const { t } = useLocale();
  const [saveError, setSaveError] = useState('');
  const term = {language, word: result.word, meaning: result.meaning, meaning_source: result.meaning_source};
  const entry = findVocabularyEntry(vocabularyActions.entries, term);
  const searchedVoa = works.some(work => isVoa(work) && result.searched_work_ids.includes(work.id));
  const noTextMatch = searchedVoa && result.status === 'no_results';
  const isSaved = (example: Example) => entry?.examples.some((item) => item.id === example.id) ?? false;
  async function onSave(example: Example) {
    setSaveError('');
    try { await vocabularyActions.save(term, example); }
    catch (err) { setSaveError(t("단어장에 저장하지 못했습니다. {0}", errorMessage(err))); }
  }
  return <div className="result-block"><div className="result-word-heading"><div><span className="tiny-label">{t(languageNames[language])}{t(" · 확정한 뜻")}</span><h3><span lang={language}>{result.word}</span><span className="word-divider">—</span><span className="result-meaning">{result.meaning}</span></h3></div><Badge tone={result.status === 'blocked' || result.status === 'error' ? 'amber' : 'neutral'}>{noTextMatch ? t("검색어와 일치하는 대사 없음") : t(resultLabels[result.status])}</Badge></div>{result.meaning_source?<MeaningCredit source={result.meaning_source}/>:!result.is_demo&&<p className="meaning-origin-note">{t("직접 입력한 뜻")}</p>}<TermSaveButton term={term} hasExamples={resultCount(result) > 0} vocabularyActions={vocabularyActions}/>{saveError && <p className="search-result-feedback feedback-error" role="alert">{saveError}</p>}
    <SelectedExamples examples={result.selected_examples} onSave={onSave} isSaved={isSaved}/>
    {result.supplement_examples.length > 0 && <section className="supplement-section" aria-label={t("외부 보완 예문")}><div className="supplement-notice"><Sparkles size={18}/><div><h4>{t("외부 보완 예문")}{result.is_demo ? t(" · 데모") : ''}</h4><p>{result.supplement_notice && t(result.supplement_notice)}</p>{result.is_demo && <small>{t("보완 문장도 직접 작성한 데모이며 실제 명언·가사가 아닙니다.")}</small>}</div></div><div className="example-grid">{result.supplement_examples.map((example, index) => <ExampleCard key={example.id} example={example} index={index} onSave={() => onSave(example)} saved={isSaved(example)}/>)}</div></section>}{!resultCount(result) && <div className="result-empty"><BookOpen size={24}/><div><strong>{result.status === 'blocked' ? t("선택한 작품에서 이용할 수 있는 대사 출처가 아직 없어요.") : result.status === 'error' || result.status === 'partial' ? t("검색을 끝까지 확인하지 못했어요.") : noTextMatch ? t("선택한 VOA 회차의 대화문에서 이 단어나 숙어를 찾지 못했어요.") : t("확인한 범위에서 이 뜻에 맞는 예문을 찾지 못했어요.")}</strong><p>{result.status === 'blocked' ? t("작품 정보와 출처 링크를 안내합니다. 권리 확인 후 실제 대사 검색이 활성화됩니다.") : result.status === 'error' || result.status === 'partial' ? t("접근 실패를 예문 없음으로 처리하거나 문장을 만들어 채우지 않습니다.") : result.is_demo ? t("데모는 안내된 체험 단어 중심의 제한된 자료를 제공합니다.") : noTextMatch ? t("철자를 확인하거나 다른 회차를 선택해 보세요.") : t("선택 작품이나 찾으려는 뜻을 조정해 다시 검색할 수 있어요.")}</p></div></div>}{result.issues.length > 0 && <ul className="result-issues">{result.issues.map((issue, index) => <li key={index}>{t(issue)}</li>)}</ul>}{result.links.length > 0 && <div className="result-links"><h4>{t("직접 확인할 출처")}</h4>{result.links.map((link, index) => <div key={`${link.url}-${index}`}><SafeLink href={link.url}>{t(link.title)}</SafeLink><span>{t(link.reason)}</span></div>)}</div>}</div>;
}

function HistoryPage({ sessions, onDelete, onDeleteAll, vocabularyActions, onLearn }: { sessions: SearchSession[]; onDelete: (session: SearchSession) => void; onDeleteAll: () => void; vocabularyActions: VocabularyActions; onLearn: () => void }) {
  const { t, locale } = useLocale();
  const [query, setQuery] = useState(''); const [lang, setLang] = useState(''); const [date, setDate] = useState(''); const [detail, setDetail] = useState<SearchSession | null>(null);
  const visible = useMemo(() => sessions.filter((session) => (!lang || session.language === lang) && (!date || new Date(session.created_at).toLocaleDateString('sv-SE') === date) && `${session.terms.map((term) => `${term.word} ${term.meaning}`).join(' ')} ${session.works.map((work) => `${selectedWorkName(work, locale)} ${work.original_title}`).join(' ')}`.toLocaleLowerCase().includes(query.toLocaleLowerCase())).sort((a, b) => b.created_at.localeCompare(a.created_at)), [sessions, query, lang, date, locale]);
  return <section className="library-page"><div className="library-heading"><div><div className="page-eyebrow">{t(pageTitles.history)}</div><h1>{t("나의 ")}<em>{t("학습장")}</em></h1><p>{t("같은 언어와 모드에서 같은 단어를 다시 찾으면 최신 결과가 표시됩니다.")}</p></div><Badge tone="green"><History size={13}/>{t("검색할 때 자동 기록")}</Badge></div><div className="storage-banner"><ShieldCheck size={17}/><p>{t("이 브라우저·기기에 저장됩니다. 브라우저 데이터를 삭제하면 기록도 삭제됩니다.")}<span>{t("단어장에 직접 저장한 항목과는 별도로 관리해요.")}</span></p></div><div className="library-toolbar"><div className="search-input"><Search size={17}/><input aria-label={t("학습장 검색")} placeholder={t("단어, 뜻, 작품으로 검색")} value={query} onChange={(event) => setQuery(event.target.value)}/></div><select aria-label={t("학습장 언어")} value={lang} onChange={(event) => setLang(event.target.value)}><option value="">{t("모든 언어")}</option><option value="en">{t("영어")}</option><option value="ja">{t("일본어")}</option><option value="ko">{t("한국어")}</option></select><input type="date" aria-label={t("검색 날짜")} value={date} onChange={(event) => setDate(event.target.value)}/></div><div className="library-actions"><span>{visible.length}{t("개의 검색 기록")}</span><div><button className="text-button latin-label" disabled={!visible.length} onClick={() => downloadText(t("DramaLogue-학습장.json"), sessionsJSON(visible), 'application/json')}><Download size={14}/>JSON</button><button className="text-button latin-label" disabled={!visible.length} onClick={() => downloadText(t("DramaLogue-학습장.md"), sessionsMarkdown(visible, locale), 'text/markdown')}><Download size={14}/>Markdown</button><button className="text-button danger-text" disabled={!sessions.length} onClick={onDeleteAll}><Trash2 size={14}/>{t("전체 삭제")}</button></div></div>{visible.length ? <div className="history-list">{visible.map((session) => <article className="history-row" key={session.id}><div className="history-date"><Clock3 size={17}/><time dateTime={session.created_at}>{formatDate(session.created_at, locale)}</time></div><button className="history-open" onClick={() => setDetail(session)}><div className="history-row-title"><h3>{session.terms.map((term) => term.word).join(' · ')}</h3><Badge>{t(languageNames[session.language])}</Badge>{session.mode === 'demo' && <Badge tone="amber">{t("데모")}</Badge>}</div><p>{session.terms.map((term) => term.meaning).join(' · ')}</p><span>{session.works.map((work) => selectedWorkName(work, locale)).join(' · ')}</span></button><div className="history-row-end"><span>{resultSummary(session, t)}</span><small>{t(resultLabels[session.status] ?? session.status)}</small><button className="icon-button" aria-label={t("{0} 검색 기록 삭제", session.terms.map((term) => term.word).join(', '))} onClick={() => onDelete(session)}><Trash2 size={16}/></button></div></article>)}</div> : <EmptyState icon={<History size={30}/>} title={sessions.length ? t("조건에 맞는 기록이 없어요") : t("첫 번째 학습을 기다리고 있어요")}>{sessions.length ? t("검색 조건을 바꿔 다시 찾아보세요.") : <><span>{t("단어를 검색하면 예문을 따로 고르지 않아도 여기에 기록됩니다.")}</span><button className="primary-button" onClick={onLearn}>{t("첫 단어 찾아보기")}</button></>}</EmptyState>}{detail && <Modal title={t("학습장 검색 기록")} onClose={() => setDetail(null)}><div className="detail-meta"><time>{formatDate(detail.created_at, locale)}</time><Badge>{t(languageNames[detail.language])}</Badge>{detail.mode === 'demo' && <Badge tone="amber">{t("데모 데이터")}</Badge>}</div><p className="detail-works">{detail.works.map((work) => selectedWorkName(work, locale)).join(' · ')}</p>{detail.results.length ? detail.results.map((result) => <ResultBlock key={result.term_id} result={result} language={detail.language} works={detail.works} vocabularyActions={vocabularyActions}/>) : <p className="result-empty">{t("검색 결과가 없습니다. 입력한 단어·뜻과 작품 선택은 보존되어 있습니다.")}</p>}{detail.terms.filter((term) => term.confirmed && !detail.results.some((result) => result.term_id === term.id)).map((term) => <div className="result-block" key={term.id}>
      <h3><span lang={detail.language}>{term.word}</span> — {term.meaning}</h3>
      <MeaningCredit source={term.meaning_source}/>
      <TermSaveButton term={{...term, language: detail.language}} vocabularyActions={vocabularyActions}/>
    </div>)}</Modal>}</section>;
}

function VocabularyPage({ entries, onDelete, onReview, onCopy, onLearn }: { entries: VocabularyEntry[]; onDelete: (entry: VocabularyEntry) => void; onReview: (entry: VocabularyEntry) => void; onCopy: (entries: VocabularyEntry[]) => void; onLearn: () => void }) {
  const { t, locale } = useLocale();
  const [query, setQuery] = useState(''); const [lang, setLang] = useState(''); const [review, setReview] = useState('');
  const visible = entries.filter((entry) => (!lang || entry.language === lang) && (!review || (review === 'done' ? entry.reviewed : !entry.reviewed)) && `${entry.word} ${entry.meaning} ${entry.examples.map((example) => example.work_title).join(' ')}`.toLocaleLowerCase().includes(query.toLocaleLowerCase())).sort((a, b) => a.number - b.number);
  return <section className="library-page"><div className="library-heading"><div><div className="page-eyebrow">{t(pageTitles.vocabulary)}</div><h1>{t("나만의 ")}<em>{t("단어장")}</em></h1><p>{t("기억하고 싶은 단어와 예문을 골라 담은 나의 작은 표현집입니다.")}</p></div><Badge tone="green"><Bookmark size={13}/>{t("직접 고른 단어와 예문")}</Badge></div><div className="vocabulary-stats"><div><span>{t("모은 단어")}</span><strong>{entries.length}<small>{t("개")}</small></strong></div><div><span>{entries.some(entry => entry.examples.some(example => !example.quote)) ? t("저장한 예문·출처") : t("저장한 예문")}</span><strong>{entries.reduce((sum, entry) => sum + entry.examples.length, 0)}<small>{t("개")}</small></strong></div><div><span>{t("복습 완료")}</span><strong>{entries.filter((entry) => entry.reviewed).length}<small>{t("개")}</small></strong></div><p>{t("하나씩, 나의 표현이 됩니다.")}<BookOpen size={35} strokeWidth={1}/></p></div><div className="library-toolbar"><div className="search-input"><Search size={17}/><input aria-label={t("단어장 검색")} placeholder={t("단어, 뜻, 작품으로 검색")} value={query} onChange={(event) => setQuery(event.target.value)}/></div><select aria-label={t("단어장 언어")} value={lang} onChange={(event) => setLang(event.target.value)}><option value="">{t("모든 언어")}</option><option value="en">{t("영어")}</option><option value="ja">{t("일본어")}</option><option value="ko">{t("한국어")}</option></select><select aria-label={t("복습 상태")} value={review} onChange={(event) => setReview(event.target.value)}><option value="">{t("모든 복습 상태")}</option><option value="todo">{t("복습 전")}</option><option value="done">{t("복습 완료")}</option></select></div><div className="library-actions"><span>{visible.length}{t("개의 단어 · 이 기기 로컬 저장")}</span><div><button className="text-button" disabled={!visible.length} onClick={() => onCopy(visible)}><Copy size={14}/>{t("복사")}</button><button className="text-button latin-label" disabled={!visible.length} onClick={() => downloadText(t("DramaLogue-단어장.md"), vocabularyMarkdown(visible, locale), 'text/markdown')}><Download size={14}/>Markdown</button><button className="text-button latin-label" disabled={!visible.length} onClick={() => downloadText(t("DramaLogue-단어장.csv"), vocabularyCSV(visible, locale), 'text/csv;charset=utf-8')}><Download size={14}/>CSV</button></div></div>{visible.length ? <div className="vocabulary-list">{visible.map((entry) => <VocabularyCard key={entry.id} entry={entry} onDelete={onDelete} onReview={onReview}/>)}</div> : <EmptyState icon={<Bookmark size={30}/>} title={entries.length ? t("조건에 맞는 단어가 없어요") : t("오래 기억하고 싶은 표현을 모아 보세요")}>{entries.length ? t("검색 조건을 바꿔 다시 찾아보세요.") : <><span>{t("검색 결과나 학습장 기록에서 단어와 뜻을 저장하세요. 예문도 원하는 것만 담을 수 있어요.")}</span><button className="primary-button" onClick={onLearn}>{t("단어 찾아보기")}</button></>}</EmptyState>}</section>;
}

function VocabularyCard({entry, onDelete, onReview}: {entry: VocabularyEntry; onDelete: (entry: VocabularyEntry) => void; onReview: (entry: VocabularyEntry) => void}) {
  const { t, locale } = useLocale();
  const [expanded, setExpanded] = useState(false);
  const detailsId = useId();
  const selected = entry.examples.filter((example) => !example.supplement_type);
  const supplemental = entry.examples.filter((example) => example.supplement_type);

  return <article className={`vocabulary-entry ${entry.reviewed ? 'reviewed-entry' : ''}`}>
    <div className="vocabulary-entry-header">
      <div>
        <span className="tiny-label">{t("단어 ")}{String(entry.number).padStart(2, '0')} · {t(languageNames[entry.language])}</span>
        <h2 lang={entry.language}>{entry.word}</h2>
        <p>{entry.meaning}</p>
      </div>
      <div>
        <button className={`review-button ${entry.reviewed ? 'reviewed' : ''}`} onClick={() => onReview(entry)} aria-pressed={entry.reviewed}>
          {entry.reviewed ? <Check size={14}/> : <span className="empty-check"/>}
          {entry.reviewed ? t("복습 완료") : t("복습 완료 표시")}
        </button>
        <button className="icon-button danger-text" aria-label={t("{0} 단어장 삭제", entry.word)} onClick={() => onDelete(entry)}><Trash2 size={16}/></button>
      </div>
    </div>
    <div className="vocabulary-disclosure">
      <button type="button" className="text-button" aria-expanded={expanded} aria-controls={detailsId} onClick={() => setExpanded(!expanded)}>
        {expanded ? <ChevronUp size={16}/> : <ChevronDown size={16}/>}
        <span>{expanded ? t("상세 접기") : t("상세 펼치기")}</span>
      </button>
      <span>{entry.examples.some(example => !example.quote) ? t("예문·출처 ") : t("예문 ")}{entry.examples.length}{t("개")}</span>
    </div>
    <div id={detailsId} hidden={!expanded}>
      {expanded && <>
        <div className="vocabulary-examples">
          {entry.meaning_sources?.map((source, index) => <MeaningCredit key={index} source={source}/>)}
          {!!selected.length && <h3 className="example-group-title">{selected.some(example => !example.quote) ? t("선택 작품 예문·출처") : t("선택 작품 예문")}</h3>}
          <SelectedExamples examples={selected}/>
          {!!supplemental.length && <h3 className="example-group-title">{t("외부 보완 예문")}</h3>}
          {supplemental.map((example, index) => <ExampleCard key={example.id} example={example} index={index}/>)}
        </div>
        <p className="entry-saved-at">{formatDate(entry.created_at, locale)}{t(" 저장")}</p>
      </>}
    </div>
  </article>;
}

function TranscriptStatus({ name, connected, scope, fullDialogue }: { name: string; connected?: boolean; scope?: TranscriptScope; fullDialogue?: boolean }) {
  const { t } = useLocale();
  const status = !connected ? t("출처 링크 · 서버 연결 대기")
    : fullDialogue && scope ? t("회차별 대화문 전체 검색 · 검토한 대사 {0}줄 · 추천 단어 {1}개 · 숙어 {2}개", scope.lines, scope.words, scope.idioms)
    : scope ? t("일반 대사 {0}줄 · 단어 {1}개 · 숙어 {2}개 · 온디맨드", scope.lines, scope.words, scope.idioms)
    : t("요청 시 확인");
  return <div className="connection-row">
    <span>{name}</span>
    <Badge tone={connected ? 'green' : 'neutral'}>{status}</Badge>
  </div>;
}

function SourcesPage({ data, error, onRetry }: { data: SourcesResponse | null; error: string; onRetry: () => void }) {
  const { t, locale } = useLocale();
  const coverageLabels: Record<string, string> = { partial: t("부분 확인"), complete_for_scope: t("명시한 범위 확인"), blocked: t("연결 제한"), not_connected: t("미연결"), demo: t("데모") };
  return <section className="sources-page"><div className="library-heading"><div><div className="page-eyebrow">{t(pageTitles.sources)}</div><h1>{t("출처와 ")}<em>{t("데이터 안내")}</em></h1><p>{t("무엇을 확인했고, 어디까지 사용할 수 있는지 투명하게 보여줍니다.")}</p></div><ShieldCheck size={36} strokeWidth={1.2}/></div><div className="source-principles"><article><div className="source-principle-heading"><span className="source-principle-icon"><Globe2 size={22}/></span><h2>{t("실제 카탈로그")}</h2></div><p>{t("허용된 작품 메타데이터와 자료 위치를 제공합니다. 목록에 있다는 이유로 대사가 확보되었다고 표시하지 않습니다.")}</p></article><article><div className="source-principle-heading"><span className="source-principle-icon"><Sparkles size={22}/></span><h2>{t("분리된 데모 체험")}</h2></div><p>{t("가상 작품과 직접 작성한 문장을 사용합니다. 실제 작품이나 인물의 대사·명언으로 소개하지 않습니다.")}</p></article><article><div className="source-principle-heading"><span className="source-principle-icon"><ShieldCheck size={22}/></span><h2>{t("권한 확인 후 대사 제공")}</h2></div><p>{t("공개 페이지의 접근 가능성과 표시·번역·저장 권리를 각각 확인합니다. 허가되지 않은 대사는 가져오지 않습니다.")}</p></article></div>{error && <div className="inline-error" role="alert"><p>{t(error)}</p><button className="secondary-button" onClick={onRetry}><RefreshCw size={15}/>{t("다시 불러오기")}</button></div>}{!data && !error && <p className="search-progress" role="status"><LoaderCircle size={18} className="spinning"/>{t("출처 상태를 불러오고 있습니다.")}</p>}{data && <><section className="settings-card"><h2>{t("현재 연결 상태")}</h2>
    <TranscriptStatus name={t("Sita Sings the Blues 공식 전사")} connected={data.providers.sita_configured} scope={data.providers.sita_scope}/>
    <TranscriptStatus name={t("VOA Learning English · Level 1 전 52화")} fullDialogue connected={data.providers.voa_configured} scope={data.providers.voa_scope}/>
    <TranscriptStatus name={t("VOA Learning English · Level 2 전 30화")} fullDialogue connected={data.providers.voa_configured} scope={data.providers.voa_level2_scope}/>
    <div className="connection-row"><span>{t("유료 웹 검색")}</span><Badge tone={data.providers.search_enabled ? 'green' : 'neutral'}>{data.providers.search_enabled ? t("활성화") : t("비활성화 · 호출 없음")}</Badge></div><div className="connection-row"><span>{t("외부 해설 API")}</span><Badge tone={data.providers.explanation_enabled ? 'green' : 'neutral'}>{data.providers.explanation_enabled ? t("활성화") : t("비활성화 · 호출 없음")}</Badge></div>{Object.entries(data.providers.dictionaries).map(([lang, state]) => <div className="connection-row" key={lang}><span>{t(languageNames[lang] ?? lang)}{t(" 사전")}</span><span>{t(state)}</span></div>)}{Object.entries(data.providers.dictionary_details??{}).filter(([,details])=>details.connected).map(([lang,details])=><div className="dictionary-provider" key={lang}><strong>{t(languageNames[lang])}{t(" 사전 · 기본 풀이: 한국어")}</strong><p>{details.coverage?.scope && t(details.coverage.scope)}</p><p><SafeLink href={details.source_url}>{details.source && t(details.source)}</SafeLink>{" · "}<SafeLink href={details.license_url}>{details.license}</SafeLink></p><p>{details.source_version}{t(" · 내려받은 부분 사전 · 검색 중 외부 전송 없음")}</p></div>)}<p className="settings-note">{t("유료 검색·해설 API는 키·이용 조건·사용 한도를 설정하기 전에는 호출하지 않습니다. ")}{data.providers.catalog_discovery_enabled === false ? t("온라인 작품 추가는 로컬 앱에서 사용할 수 있습니다.") : t("온라인 작품 검색은 키가 필요 없는 Wikidata 공개 메타데이터 API를 사용합니다.")}{t(" 비밀키를 브라우저에 저장하지 않습니다.")}</p></section><section className="coverage-section"><h2>{t("카탈로그 범위와 확인 현황")}</h2><div className="coverage-grid">{data.coverage.map((item, index) => <article key={`${item.source_id}-${index}`}><div><Badge tone={item.status === 'complete_for_scope' ? 'green' : 'neutral'}>{coverageLabels[item.status] ?? item.status}</Badge><span>{item.imported_count.toLocaleString()}{t("개 레코드")}</span></div><h3>{t(item.scope)}</h3><p>{t(item.note)}</p><small>{item.checked_at ? t("확인: {0}", formatDate(item.checked_at, locale)) : t("아직 확인되지 않았습니다.")}</small></article>)}</div></section><section className="source-registry"><h2>{t("출처별 접근과 이용 권한")}</h2><p className="section-description">{t("기술적으로 열리는 페이지도 대사 표시·저장을 허용하지 않을 수 있습니다.")}</p>{data.sources.map((source) => <details className="source-row" key={source.id}><summary><div><strong>{t(source.name)}</strong><span>{t(source.reuse_status)}</span></div><div><Badge tone={source.rights.display_excerpt ? 'green' : 'amber'}>{source.rights.display_excerpt ? t("표시 허용 범위 확인") : t("대사 제공 불가 / 확인 필요")}</Badge><ChevronRight size={16}/></div></summary><div className="source-detail"><p>{t(source.note)}</p><dl><div><dt>{t("기술적 접근")}</dt><dd>{t(source.access_status)}</dd></div><div><dt>{t("robots 확인")}</dt><dd>{t(source.robots_status)}</dd></div><div><dt>{t("확인 시각")}</dt><dd>{formatDate(source.checked_at, locale)}</dd></div></dl><div className="rights-grid">{[[t("자동 접근"), source.rights.auto_access], [t("발췌 표시"), source.rights.display_excerpt], [t("번역"), source.rights.translate], [t("기기 저장"), source.rights.persist_text], [t("내보내기"), source.rights.export_text], [t("외부 LLM 전송"), source.rights.send_to_llm]].map(([label, allowed]) => <span key={String(label)}><span>{label}</span><strong className={allowed ? 'allowed' : ''}>{allowed ? t("허용 범위 있음") : t("허용 안 됨 / 미확인")}</strong></span>)}</div><p className="settings-note">{t(source.rights.note)}</p><div className="source-actions"><SafeLink href={source.url}>{t("출처 방문")}</SafeLink><SafeLink href={source.terms_url}>{t("이용 조건")}</SafeLink></div></div></details>)}</section></>}<section className="settings-card"><h2>{t("내 기록의 저장 범위")}</h2><p>{t("학습장은 검색 결과를 자동 기록하고, 나만의 단어장은 직접 저장한 단어와 뜻, 고른 예문을 보관합니다. 둘은 독립되어 있어 한쪽을 삭제해도 다른 쪽은 유지됩니다.")}</p><p>{t("로그인이나 클라우드 동기화가 없는 로컬 앱입니다. 같은 브라우저와 실행 주소에서 기록을 다시 열 수 있습니다. 보존 권한이 없는 텍스트는 저장하지 않으며, 내보내기에도 같은 제한을 적용합니다.")}</p><p className="settings-note">{t("Google Docs 저장과 기기 간 동기화는 현재 제공하지 않습니다.")}</p></section></section>;
}
