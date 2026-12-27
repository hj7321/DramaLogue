import {createElement} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {describe, expect, it} from 'vitest';
import {SelectedExamples} from '../../frontend/src/components/ExampleCard';
import {sessionsJSON, sessionsMarkdown, vocabularyCSV, vocabularyMarkdown} from '../../frontend/src/export';
import {listSessions, listVocabulary, saveSession, saveVocabularyExample} from '../../frontend/src/storage';
import type {Example} from '../../frontend/src/types';
import {example, session} from './fixtures';

// Use the fictional fixture text even when testing the VOA display and retention rules.
const match: Example = {
  ...example, kind: 'transcript', verification: 'source_verified', source_id: 'voa-learning-english',
  sense_verified: false, meaning: '', explanation: '', context: null,
  rights: {...example.rights, persist_text: false, export_text: false},
};

describe('VOA transcript matches', () => {
  it('highlights unreviewed text without inferring a contextual meaning or translation', () => {
    const html = renderToStaticMarkup(createElement(SelectedExamples, {examples: [match]}));
    expect(html).toContain('<mark>light</mark>');
    expect(html).toContain('원문 일치 · 뜻 미확인');
    expect(html).toContain('선택한 뜻으로 쓰였는지는 확인되지 않았어요.');
    expect(html).toContain('한국어 번역과 장면 맥락은 아직 준비되지 않았어요.');
    expect(html).not.toMatch(/context-meaning|example-explanation|example-context|선택한 뜻과 일치/);
  });

  it('separates matches from verified examples, including records predating sense_verified', () => {
    const legacy = {...example, id: 'reviewed', verification: 'source_verified' as const};
    const translated = {...match, explanation: example.explanation};
    const html = renderToStaticMarkup(createElement(SelectedExamples, {examples: [translated, legacy]}));
    expect(html).toContain('선택한 뜻과 일치 · 1건');
    expect(html).toContain('대본에서 찾은 표현 · 1건');
    expect(html.match(/context-meaning/g)).toHaveLength(1);
    expect(html.match(/example-explanation/g)).toHaveLength(2);
    expect(html).not.toContain('한국어 번역과 장면 맥락');
  });

  it('keeps the chosen meaning and the match label in history, vocabulary and localized exports', async () => {
    const journal = session();
    journal.results[0].selected_examples = [match];
    await saveSession(journal);
    await saveVocabularyExample({...journal.terms[0], language: journal.language, example: match});
    const [history] = await listSessions();
    const [saved] = await listVocabulary();
    const html = renderToStaticMarkup(createElement(SelectedExamples, {examples: saved.examples}));
    expect(html).toContain('원문 일치 · 뜻 미확인');
    expect(html).not.toContain('한국어 번역과 장면 맥락');
    const exported = JSON.parse(sessionsJSON([journal])).sessions[0];
    for (const item of [history.results[0].selected_examples[0], saved.examples[0], exported.results[0].selected_examples[0]]) {
      expect(item).toMatchObject({
        sense_verified: false, source_url: match.source_url, quote: '', segments: [],
        meaning: '', explanation: '', context: null,
      });
    }
    for (const locale of ['ko', 'en'] as const) {
      for (const text of [sessionsMarkdown([history], locale), vocabularyMarkdown([saved], locale), vocabularyCSV([saved], locale)]) {
        expect(text).toContain(locale === 'ko' ? '원문 일치 · 뜻 미확인' : 'Text match · Meaning unverified');
        expect(text).toContain(match.source_url);
        expect(text).toContain(journal.terms[0].meaning);
        expect(text).not.toContain(match.quote);
      }
    }
  });
});
