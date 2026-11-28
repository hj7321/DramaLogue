import {afterEach, beforeEach, expect, it, vi} from 'vitest';
import type {SearchRequest, SearchResult} from '../../frontend/src/types';
import {session} from './fixtures';

const input: SearchRequest = {
  mode:'demo', language:'en', explanation_language:'ko', work_ids:['a', 'b'],
  term:{id:'first', word:'light', meaning:'빛', confirmed:true},
};

function serve(policy = 'private, max-age=3600', status: SearchResult['status'] = 'complete') {
  const fetch = vi.fn(async () => Response.json({...session().results[0], status}, {
    headers:{'Cache-Control':policy},
  }));
  vi.stubGlobal('fetch', fetch);
  return fetch;
}

beforeEach(() => { vi.resetModules(); vi.useFakeTimers(); });
afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers(); });

it.each([3600, 7200])('reuses a checked sense for at most one hour when max-age is %i', async maxAge => {
  const fetch = serve(`private, max-age=${maxAge}`);
  const {searchTerm} = await import('../../frontend/src/api');
  await searchTerm(input);
  vi.advanceTimersByTime(3_599_999);
  const next = await searchTerm({...input, term:{...input.term, id:'second'}});
  expect(next.term_id).toBe('second');
  expect(fetch).toHaveBeenCalledTimes(1);
  vi.advanceTimersByTime(1);
  await searchTerm(input);
  expect(fetch).toHaveBeenCalledTimes(2);
});

it('keys results by meaning, learning mode and ordered works', async () => {
  const fetch = serve();
  const {searchTerm} = await import('../../frontend/src/api');
  await searchTerm(input);
  await searchTerm({...input, term:{...input.term, meaning:'가벼운'}});
  await searchTerm({...input, mode:'real'});
  await searchTerm({...input, work_ids:['b','a']});
  expect(fetch).toHaveBeenCalledTimes(4);
});

it.each(['no-store', 'private, max-age=0'])('respects the server policy %s', async policy => {
  const fetch = serve(policy);
  const {searchTerm} = await import('../../frontend/src/api');
  await searchTerm(input);
  await searchTerm(input);
  expect(fetch).toHaveBeenCalledTimes(2);
});

it('retries incomplete searches and honors a shorter source lifetime on a verified empty result', async () => {
  const {searchTerm} = await import('../../frontend/src/api');
  serve('private, max-age=3600','partial');
  await searchTerm(input);
  const fetch = serve('private, max-age=10','no_results');
  await searchTerm(input);
  await searchTerm(input);
  expect(fetch).toHaveBeenCalledTimes(1);
  vi.advanceTimersByTime(10_000);
  await searchTerm(input);
  expect(fetch).toHaveBeenCalledTimes(2);
});
