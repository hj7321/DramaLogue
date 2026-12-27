import {expect, it} from 'vitest';
import {sessionsJSON, sessionsMarkdown} from '../../frontend/src/export';
import {searchScope, selectLesson} from '../../frontend/src/selection';
import type {Work} from '../../frontend/src/types';
import {rights, session, work} from './fixtures';

function course(level: number, last: number, title: string): Work {
  const id = `voa:lets-learn-english-level-${level}`;
  const source_id = 'voa-learning-english';
  return {...work, id, source_id, title: `Let's Learn English - Level ${level}`, is_demo: false,
    assets: [1, last].map(episode => ({
      id: `${id}-${episode}`, work_id: id, source_id, language: 'en', kind: 'transcript',
      season: null, episode, episode_title: episode === last ? title : 'First episode',
      edition: null, has_timecodes: false, accuracy: '', source_url: `https://example.org/${level}/${episode}`, rights,
    })),
  };
}

const level1 = course(1, 52, 'Taking Chances');
const level2 = course(2, 30, 'Dream a Little Dream');

it('sends only the episode fields for selected levels and defaults each to episode one', () => {
  expect(searchScope([work])).toEqual({work_ids: [work.id]});
  expect(searchScope([selectLesson(level1)])).toEqual({work_ids: [level1.id], voa_episode: 1});
  expect(searchScope([selectLesson(level2)])).toEqual({work_ids: [level2.id], voa_level2_episode: 1});
});

it('keeps both selected lessons and their search order in a history snapshot', () => {
  const record = session();
  record.works = [selectLesson(level2, 30), selectLesson(level1, 52)];
  const snapshot = JSON.parse(sessionsJSON([record])).sessions[0];
  expect(snapshot.works.map((item: Work) => item.assets?.length)).toEqual([1, 1]);
  expect(searchScope(snapshot.works)).toEqual({
    work_ids: [level2.id, level1.id], voa_level2_episode: 30, voa_episode: 52,
  });
  const text = sessionsMarkdown([record], 'en');
  expect(text).toContain('Level 2 · Episode 30 · Dream a Little Dream');
  expect(text).toContain('Level 1 · Episode 52 · Taking Chances');
});
