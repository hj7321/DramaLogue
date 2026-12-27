export type Language = 'en' | 'ja' | 'ko';
export type Mode = 'real' | 'demo';
export type Difficulty = 'low' | 'medium' | 'high';
export type ExpressionKind = 'all' | 'word' | 'idiom';
export interface Recommendation {
  dictionary_candidate_id?:string|null;
  id:string;word:string;meaning:string;kind:'word'|'idiom';difficulty:Difficulty;
  everyday_reason:string;difficulty_reason:string;
  evidence:{work_id:string;work_title:string;source_url:string;example_id:string}[];
  frequency:{zipf:number;source_url:string}|null;
  reference?:{cefr_levels:string[];cefr_entries?:{pos:string;level:string}[];cefr_source_url:string|null;cefr_note:string|null};
}
export interface RecommendationResponse {
  status:'ready'|'blocked'|'empty';items:Recommendation[];is_demo:boolean;notice:string;issues:string[];
  coverage:{eligible_count:number;returned_count:number;work_ids:string[]};
  method:{label:string;description:string;source_urls:string[]};
}
export type MediaType = 'live_action_series' | 'tv_series' | 'anime_series' | 'educational_series' | 'film' | 'other';
export interface Rights { auto_access:boolean; display_excerpt:boolean; translate:boolean; send_to_llm:boolean; persist_text:boolean; retain_url:boolean; export_text:boolean; expires_at:string|null; evidence_url:string|null; note:string }
export interface TextAsset {id:string;work_id:string;source_id:string;language:string|null;kind:string;season:number|null;episode:number|null;episode_title:string|null;sample_word?:string|null;sample_meaning?:string|null;edition:string|null;has_timecodes:boolean;accuracy:string;source_url:string;rights:Rights}
export interface WorkImage {role:'poster'|'still'|'title_card'|'key_art';role_evidence:string;role_evidence_url:string;url:string;source_url:string;license_name:string;license_url:string;attribution:string;kind:'representative_image';checked_at:string;filename?:string;evidence_url?:string}
export interface SourceIndexLink {source_id:string;title:string;url:string;note:string;checked_at:string}
export interface Work {id:string;imdb_id?:string|null;title:string;original_title:string|null;aliases:string[];media_type:MediaType;countries:string[];original_language:Language|null;text_languages:string[];year:number|null;source_id:string;source_url:string;status:'metadata_only'|'text_listed'|'original_verified'|'rights_blocked'|'demo';verified_episode_count:number|null;declared_episode_count:number|null;is_demo:boolean;provenance:Record<string,string>;assets?:TextAsset[];source_links?:SourceIndexLink[];image?:WorkImage|null}
export interface Source {id:string;name:string;url:string;terms_url:string|null;robots_status:string;access_status:string;reuse_status:string;note:string;checked_at:string;rights:Rights}
export interface CatalogCoverage {source_id:string;scope:string;status:'not_connected'|'partial'|'complete_for_scope'|'blocked'|'demo';imported_count:number;checked_at:string|null;note:string}
export interface Example {id:string;work_id:string|null;work_title:string;original_title:string|null;media_type:string;countries:string[];year:number|null;season:number|null;episode:number|null;episode_title:string|null;language:Language;kind:string;quote:string;segments:{text:string;match:boolean}[];match_type:'exact'|'inflected';sense_verified?:boolean;meaning:string;explanation:string;context:string|null;source_id:string;source_name:string;source_url:string;verified_at:string;verification:'demo'|'source_verified';supplement_type:string|null;rights:Rights;retention_notice?:string}
export interface MeaningSource {kind?:'dictionary'|'reviewed';source:string;source_url:string;license:string;license_url:string;original_definition:string;modified:boolean;lemma?:string|null}
export interface SearchTerm {id:string;word:string;meaning:string;confirmed:boolean;meaning_source?:MeaningSource|null}
export type UiLanguage = 'ko' | 'en';
export interface SearchScope {work_ids:string[];voa_episode?:number;voa_level2_episode?:number}
export interface SearchRequest extends SearchScope {mode:Mode;language:Language;explanation_language:UiLanguage;term:SearchTerm}
export interface SearchResult {term_id:string;word:string;meaning:string;meaning_source?:MeaningSource|null;status:'complete'|'no_results'|'blocked'|'partial'|'error';selected_examples:Example[];supplement_examples:Example[];supplement_notice:string|null;links:{title:string;url:string;reason:string;retain_url?:boolean}[];issues:string[];searched_work_ids:string[];is_demo:boolean}
export interface SearchSession {id:string;created_at:string;mode:Mode;language:Language;explanation_language:string;works:Work[];terms:SearchTerm[];results:SearchResult[];status:'running'|'complete'|'partial'|'error'|'interrupted'}
export interface VocabularyEntry {id:string;number:number;language:Language;word:string;meaning:string;meaning_sources?:MeaningSource[];examples:Example[];created_at:string;reviewed:boolean}
export interface CatalogQuery {mode:Mode;language:Language;q?:string;media_type?:string;country?:string;status?:string;cursor?:string;limit?:number;text_language?:string}
export interface CatalogResponse {items:Work[];next_cursor:string|null;total:number;coverage:CatalogCoverage[]}
export interface DiscoveryResponse {items:Work[];status:'complete'|'partial'|'error';issues:string[];added_count:number}
export interface DictionaryDetails {connected:boolean;definition_language:string;headwords?:number;source?:string;source_url?:string;license?:string;license_url?:string;source_version?:string;coverage?:{senses?:number;scope?:string}}
export interface TranscriptScope {lines:number;words:number;idioms:number}
export interface SourcesResponse {sources:Source[];coverage:CatalogCoverage[];providers:{search_enabled:boolean;explanation_enabled:boolean;catalog_discovery_enabled?:boolean;sita_configured?:boolean;sita_scope?:TranscriptScope;voa_configured?:boolean;voa_scope?:TranscriptScope;voa_level2_scope?:TranscriptScope;dictionaries:Record<string,string>;dictionary_details?:Record<string,DictionaryDetails>}}
export interface MeaningItem {word:string;candidates:{id:string;definition:string;language:string;source:string;source_url:string;license?:string;license_url?:string;lemma?:string;pos?:string;lookup_type?:'exact'|'inflected'|'reviewed'}[];status:'available'|'unconnected'|'not_found';total_candidates?:number;notice?:string|null}
