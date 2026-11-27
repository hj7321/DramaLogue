import type {CatalogQuery,CatalogResponse,DiscoveryResponse,Language,MeaningItem,Mode,SearchRequest,SearchResult,SourcesResponse} from './types';
import type {Difficulty,ExpressionKind,RecommendationResponse} from './types';
async function request<T>(path:string,init:RequestInit={}):Promise<T>{
  const response=await fetch(path,{...init,headers:{'Content-Type':'application/json',...init.headers}});
  if(!response.ok){let message=`요청을 처리하지 못했습니다 (${response.status}).`;try{const body=await response.json();if(typeof body.detail==='string')message=body.detail;}catch{/* plain error response */}throw new Error(message);}
  return response.json();
}
export function getCatalog(params:CatalogQuery,signal?:AbortSignal){const query=new URLSearchParams();Object.entries(params).forEach(([key,value])=>{if(value!==undefined&&value!=='')query.set(key,String(value))});return request<CatalogResponse>(`/api/catalog?${query}`,{signal});}
export function getSources(){return request<SourcesResponse>('/api/sources');}
export function discoverCatalog(q:string,language:Language,signal?:AbortSignal){return request<DiscoveryResponse>('/api/catalog/discover',{method:'POST',body:JSON.stringify({q,language}),signal});}
export function getMeanings(language:Language,words:string[],mode:Mode){return request<{items:MeaningItem[]}>('/api/meanings',{method:'POST',body:JSON.stringify({language,words,mode,explanation_language:'ko'})});}
export function searchTerm(input:SearchRequest){return request<SearchResult>('/api/search',{method:'POST',body:JSON.stringify(input)});}
export function getRecommendations(input:{mode:Mode;language:Language;work_ids:string[];difficulty:Difficulty;kind:ExpressionKind},signal?:AbortSignal){return request<RecommendationResponse>('/api/recommendations',{method:'POST',body:JSON.stringify(input),signal});}
