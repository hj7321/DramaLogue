import type {CatalogQuery,CatalogResponse,DiscoveryResponse,Language,MeaningItem,Mode,SearchRequest,SearchResult,SourcesResponse} from './types';
import type {Difficulty,ExpressionKind,RecommendationResponse,SearchScope} from './types';
async function requestResponse(path:string,init:RequestInit={}):Promise<Response>{
  const response=await fetch(path,{...init,headers:{'Content-Type':'application/json',...init.headers}});
  if(!response.ok){let message=`요청을 처리하지 못했습니다 (${response.status}).`;try{const body=await response.json();if(typeof body.detail==='string')message=body.detail;}catch{/* plain error response */}throw new Error(message);}
  return response;
}
async function request<T>(path:string,init:RequestInit={}):Promise<T>{
  return (await requestResponse(path,init)).json();
}
export function getCatalog(params:CatalogQuery,signal?:AbortSignal){const query=new URLSearchParams();Object.entries(params).forEach(([key,value])=>{if(value!==undefined&&value!=='')query.set(key,String(value))});return request<CatalogResponse>(`/api/catalog?${query}`,{signal});}
export function getSources(){return request<SourcesResponse>('/api/sources');}
export function discoverCatalog(q:string,language:Language,signal?:AbortSignal){return request<DiscoveryResponse>('/api/catalog/discover',{method:'POST',body:JSON.stringify({q,language}),signal});}
export function getMeanings(language:Language,words:string[],mode:Mode,explanationLanguage:SearchRequest['explanation_language']='ko',scope?:SearchScope){
  return request<{items:MeaningItem[]}>('/api/meanings',{method:'POST',body:JSON.stringify({language,words,mode,explanation_language:explanationLanguage,...scope})});
}
const recentSearches = new Map<string, {expiresAt: number; result: SearchResult}>();

export async function searchTerm(input: SearchRequest): Promise<SearchResult> {
  const {mode, language, explanation_language, work_ids, term} = input;
  const key = JSON.stringify([mode, language, explanation_language, work_ids, input.voa_episode, input.voa_level2_episode,
    term.word, term.meaning, term.meaning_source ?? null, term.confirmed]);
  const now = Date.now();
  for (const [entryKey, entry] of recentSearches) {
    if (entry.expiresAt <= now) recentSearches.delete(entryKey);
  }
  const cached = recentSearches.get(key);
  if (cached) return {...structuredClone(cached.result), term_id: term.id};

  const response = await requestResponse('/api/search', {method:'POST', body:JSON.stringify(input)});
  const receivedAt = Date.now();
  const result: SearchResult = await response.json();
  // Only reuse responses explicitly permitted by this API for a single browser.
  const policy = /^private, max-age=(\d+)$/.exec(response.headers.get('Cache-Control') ?? '');
  if (policy && (result.status === 'complete' || result.status === 'no_results')) {
    const seconds = Math.min(60 * 60, Number(policy[1]));
    if (seconds > 0) {
      const oldest = recentSearches.keys().next().value;
      if (recentSearches.size >= 64 && oldest !== undefined) recentSearches.delete(oldest);
      recentSearches.set(key, {expiresAt: receivedAt + seconds * 1000, result: structuredClone(result)});
    }
  }
  return result;
}
export function getRecommendations(input:SearchScope & {mode:Mode;language:Language;explanation_language?:SearchRequest['explanation_language'];difficulty:Difficulty;kind:ExpressionKind},signal?:AbortSignal){return request<RecommendationResponse>('/api/recommendations',{method:'POST',body:JSON.stringify(input),signal});}
