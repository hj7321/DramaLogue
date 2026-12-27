import {ArrowUpRight, ChevronDown, ChevronLeft, ChevronRight} from 'lucide-react';
import {episodeLabel, useLocale} from '../i18n';
import {voaLevel} from '../selection';
import type {Work} from '../types';
import {SafeLink} from './Shared';

interface Props {
  series: Work;
  episode: number;
  disabled: boolean;
  onChange: (episode: number) => void;
}

export default function LessonPicker({series, episode, disabled, onChange}: Props) {
  const {t} = useLocale();
  const lessons = series.assets ?? [];
  const index = lessons.findIndex(asset => asset.episode === episode);
  const lesson = lessons[index];
  if (!lesson) return null;
  const previous = lessons[index - 1]?.episode;
  const next = lessons[index + 1]?.episode;
  const level = voaLevel(series);
  const id = `voa-level-${level}-episode`;
  return <div className="lesson-picker" role="group" aria-label={series.title}>
    <div className="lesson-heading">
      <label htmlFor={id}>{t("VOA Level {0} 회차 선택", level)}</label>
      <SafeLink href={lesson.source_url}>{t("공식 원문")}<ArrowUpRight size={14} aria-hidden="true"/></SafeLink>
    </div>
    <div className="lesson-controls">
      <button type="button" className="icon-button" disabled={disabled || previous == null}
        aria-label={t("이전 회차")} onClick={() => previous != null && onChange(previous)}>
        <ChevronLeft size={18} aria-hidden="true"/>
      </button>
      <div className="lesson-select">
        <select id={id} disabled={disabled} value={episode} onChange={event => onChange(Number(event.target.value))}>
          {lessons.map(asset => <option key={asset.id} value={asset.episode ?? ''}>{episodeLabel(asset, t)}</option>)}
        </select>
        <span aria-live="polite" aria-atomic="true">{episodeLabel(lesson, t)}</span>
        <ChevronDown size={16} aria-hidden="true"/>
      </div>
      <button type="button" className="icon-button" disabled={disabled || next == null}
        aria-label={t("다음 회차")} onClick={() => next != null && onChange(next)}>
        <ChevronRight size={18} aria-hidden="true"/>
      </button>
    </div>
    {lesson.sample_word && <p className="field-help">
      {t("추천 표현")} · <strong lang="en">{lesson.sample_word}</strong>
      {lesson.sample_meaning && <span lang="ko"> ({lesson.sample_meaning})</span>}
    </p>}
  </div>;
}
