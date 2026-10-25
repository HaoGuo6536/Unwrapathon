// Hand-written mirrors of report/run_artifact.py, contracts.py and label/models.py.
export type SourceType = 'reddit' | 'app_store' | 'youtube' | 'twitter_support' | 'steam'
export type Verdict = 'VERIFIED' | 'PARTIAL' | 'REJECTED'
export type FailureReason = 'ID_NOT_IN_THEME' | 'ID_UNKNOWN' | 'QUOTE_NOT_VERBATIM' | 'QUOTE_TOO_SHORT'
  | 'OUTSIDE_MEMBER_SPAN' | 'FRAGMENT_TOO_SHORT' | 'NOT_WORD_ALIGNED'
export interface Citation { record_id: string; quote: string }
export interface CitationFailure extends Citation { reason: FailureReason }
export interface ThemeLabel { label: string; summary: string; citations: Citation[]; confidence: number }
// Shape borrowed from UT-DOM src/knowledge/egks/contracts.py (VerificationResult).
export interface VerificationResult {
  verdict: Verdict; checked: number; passed: number; failures: CitationFailure[]; explanation: string
}
// Dimension names borrowed from UT-DOM src/knowledge/egks/contracts.py (TrustBreakdown).
export interface TrustBreakdown {
  source_reliability: number; temporal_freshness: number; corroboration: number
  citation_quality: number; internal_consistency: number; provenance_integrity: number; total: number
}
export interface TemporalState {
  bucket_seconds: number; origin: number; s: number[]
  // List endpoints strip a and e (n and x stay for the share chart); theme detail keeps all.
  n?: number[]; x?: number[]; a?: number[]; e?: number[]
  emerging: boolean; fading: boolean; emerging_score: number; rank_score: number | null
}
export interface LabelAttempt {
  theme_id: string; attempt: number; model_requested: string; model_served: string | null
  fell_back: boolean; stop_reason: string | null; refusal_category: string | null
  label: ThemeLabel | null; verification: VerificationResult; limit_warnings: string[]
  usage: Record<string, unknown>; cache_hit: boolean; error: string | null
  api_calls: number; skipped_small_child: boolean
}
export interface Theme {
  theme_id: string; member_record_ids: string[]; parent_theme_id: string | null
  // Stripped by /themes and /emerging.
  member_block_ids?: string[]; centroid?: number[]; label_attempts?: LabelAttempt[]
  bucket_counts: Record<string, number>; state: TemporalState | null
  label: ThemeLabel | null; verification: VerificationResult | null
  child_theme_ids: string[]; record_count: number; trust: TrustBreakdown
  drift?: {
    delta: number; p: number; shifting: boolean
    shifting_buckets?: number[]; bucket?: number; model_sha256?: string
    threshold_source?: 'synthetic_e10'
    quotes?: { record_id: string; block_id: string; quote: string; score: number }[]
    // Readout-day blocks and those below the quote floor; absent on older runs.
    day_blocks?: number | null; loose_blocks?: number | null
  } | null
}
export type RunTheme = Theme
export interface ThemeDetail extends Theme { children: Theme[] }
export interface Topic {
  topic_id: string; label: ThemeLabel | null; verification: VerificationResult | null
  theme_ids: string[]; bucket_counts: Record<string, number>; state: TemporalState | null
  trust: TrustBreakdown
  // PLAN-020 D2: merged by the 10-topic cap, or set aside beyond it ("Other topics").
  merged_by_cap?: boolean; set_aside?: boolean
  // Future: PLAN-013 change 9; absent on current runs.
  drift?: { delta: number; p: number; shifting: boolean }
  // The topic's reviews by per-review polarity (stars or a Steam recommendation); absent on older servers.
  sentiment?: Record<ReviewSentiment, number>
}
export interface RunRecord { source_type: SourceType; source_uri: string; content_raw: string; timestamp_source: number }
// sentiment: the Overview's per-review polarity (stars or a Steam recommendation).
export interface RecordDetail extends RunRecord { record_id: string; sentiment?: ReviewSentiment }
export interface Counts {
  raw_items: number | null; records: number | null; exact_duplicates: number | null
  near_duplicates: number | null; blocks: number | null; noise_blocks: number | null; themes: number
}
export interface Timings {
  ingest?: number | null; embed?: number | null; themes?: number | null
  temporal?: number | null; label?: number | null; group?: number | null; report?: number | null
}
export interface RunMeta {
  // Added by API list endpoints; optional for compatibility with older servers.
  dataset?: string
  commit: string; commit_dirty: boolean | null; embedding_model: string | null
  embedding_sha256?: string | null
  round0_path: string | null; hdbscan_impl: string | null; gate_source: string | null
  gate_params?: Record<string, unknown> | null; detector?: string | null
  policy?: Record<string, unknown> | null; settings_sha256?: string | null
  label_models_served: string[] | null; bucket_seconds: number | null
  bucket_origin: number | null; latest_bucket: number | null
  counts: Counts; timings_s: Timings; fallbacks: string[]; trust_label: string
  trust_formulas: Record<string, string>; trust_weights: Record<string, number>
}
export interface RunArtifact {
  schema_version: 1; dataset: string; source_type: SourceType; generated_at: string
  meta: RunMeta; themes: Theme[]; records: Record<string, RunRecord>; topics?: Topic[]
}
export interface ThemeListResponse { meta: RunMeta; themes: Theme[] }
export interface TopicListResponse { meta: RunMeta; topics: Topic[] }
export interface AskAnswer {
  question: string; theme_ids: string[]; window: Record<string, unknown> | null
  label: ThemeLabel | null; verification: VerificationResult | null
  source: 'cache' | 'live'; error: string | null; evidence_ids: string[]
}

// Hand-written mirrors of report/unwrapped.py and report/ransom.py.
export interface RansomFragment extends Citation { theme_id: string; date: string; source_uri: string }
export interface RansomAnswer {
  question: string; theme_ids: string[]; topic_ids: string[]; window: Record<string, unknown> | null
  fragments: RansomFragment[]; verification: VerificationResult
  source: 'cache' | 'live' | 'lucky_dip'; error: string | null; pool_ids: string[]
}
export interface UnwrappedCardData {
  card_id: string; title: string; rule: string; parameters: Record<string, unknown>
  scope_record_ids: string[]; numbers: Record<string, unknown>; topic_id: string | null
  topic_label: string | null; quotes: Citation[]; quote_topic_ids: Record<string, string>
  verification: VerificationResult; withheld: string | null; note?: RansomAnswer | null
}
export interface UnwrappedData {
  schema_version: 1; dataset: string; window: { start: string | null; end: string | null; days: number }
  cards: UnwrappedCardData[]; inputs_sha256: Record<string, string | null>; fallbacks: string[]
}

// Hand-written mirrors of hub/app.py, hub/search.py and hub/jobs.py.
export interface HubInfo {
  builds_enabled: boolean; search_enabled: boolean; offline: boolean
  call_cap: number; default_dataset: string | null
}
export interface Dataset {
  slug: string; title: string; source_type: SourceType; records: number | null
  topics: number; window: number | null; created_at: string | number | null
  protected: boolean; loaded: boolean; has_unwrapped: boolean
  pulled_days?: number | null
  // The requested date range (else the reviews' first and last days), and the one app it was built from.
  start_date?: string | null; end_date?: string | null; app_id?: string | null
}
export type ReviewSentiment = 'positive' | 'neutral' | 'negative' | 'unrated'
export interface OverviewReview extends RecordDetail {
  sentiment: ReviewSentiment; stars: number | null; recommended: boolean | null
  helpful_votes: number | null; app_version: string | null; playtime_hours: number | null
}
export interface OverviewActivity extends Record<ReviewSentiment, number> { date: string; count: number }
export interface OverviewData {
  dataset: string
  product: { title: string; source_type: SourceType; source_uri: string | null }
  window: { start: string | null; end: string | null; days: number }
  total_reviews: number; matched_reviews: number
  sentiment: Record<ReviewSentiment, number>
  activity: OverviewActivity[]; keywords: { keyword: string; count: number }[]
  capabilities: { ratings: boolean; helpful_votes: boolean }
  coverage: 'all_retained' | 'theme_members_only'; coverage_note: string | null
  excluded_records: number | null; reviews: OverviewReview[]; offset: number; limit: number
}
export interface OverviewFilters {
  sentiment: ReviewSentiment | 'all'; rating: string; keyword: string; q: string
  sort: 'newest' | 'oldest' | 'helpful'; offset: number; limit: number
}
export interface SearchResult {
  source: 'steam' | 'gplay'; app_id: string; title: string; developer?: string
  exists: boolean; protected: boolean
}
export interface BuildRequest {
  source: 'steam' | 'gplay'; app_id: string; days: number; max_items: number
  language: string; lang: string; country: string; rebuild: boolean; offline: boolean
  rehearse_c8: boolean; title: string | null
  // PLAN-020 D3: newest chunk first, extended while there are fewer than min_topics topics.
  chunk_days?: number; min_topics?: number
  // Last UTC day of the window (YYYY-MM-DD); days counts back from it. Absent means today.
  end_date?: string | null
}
export type BuildState = 'queued' | 'running' | 'succeeded' | 'failed' | 'quota_stopped' | 'capped' | 'cancelled' | 'interrupted'
export interface BuildJob {
  job_id: string; slug: string; request: BuildRequest; state: BuildState; stage: string
  stages_done: string[]; started_at: number; elapsed_s: number; gemini_answers: number; call_cap: number
  raw: { cached_today: boolean; records: number | null; fetched_reviews?: number; fetched_pages?: number }
  summary: { records: number | null; themes: number | null; topics: number | null; verdicts: Record<string, number>; pulled_days?: number | null; selected_reviews?: number | null; source_exhausted?: boolean }
  error: string | null; hint: string | null; log_tail?: string[]
}
