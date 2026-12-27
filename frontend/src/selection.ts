import type {SearchScope, Work} from './types';

export function isVoa(work: Work) {
  return work.source_id === 'voa-learning-english';
}

// Keep the series in the catalog. Preferences and history need just the chosen
// lesson, even when the user changes catalog filters before starting a search.
export function selectLesson(series: Work, episode = 1): Work {
  const lesson = series.assets?.find(asset => asset.episode === episode);
  return {...series, aliases: [], source_links: [], assets: lesson ? [lesson] : []};
}

export function searchScope(works: Work[]): SearchScope {
  const scope: SearchScope = {work_ids: works.map(work => work.id)};
  const voa = works.find(isVoa);
  if (voa) scope.voa_episode = voa.assets?.[0]?.episode ?? 1;
  return scope;
}
