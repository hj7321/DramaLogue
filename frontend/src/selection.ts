import type {SearchScope, Work} from './types';

export function isVoa(work: Work) {
  return work.source_id === 'voa-learning-english';
}

export function voaLevel(work: Work) {
  return work.id === 'voa:lets-learn-english-level-2' ? 2 : 1;
}

// Keep the series in the catalog. Preferences and history need just the chosen
// lesson, even when the user changes catalog filters before starting a search.
export function selectLesson(series: Work, episode = 1): Work {
  const lesson = series.assets?.find(asset => asset.episode === episode);
  return {...series, aliases: [], source_links: [], assets: lesson ? [lesson] : []};
}

export function searchScope(works: Work[]): SearchScope {
  const scope: SearchScope = {work_ids: works.map(work => work.id)};
  for (const work of works.filter(isVoa)) {
    const key = voaLevel(work) === 2 ? 'voa_level2_episode' : 'voa_episode';
    scope[key] = work.assets?.[0]?.episode ?? 1;
  }
  return scope;
}
