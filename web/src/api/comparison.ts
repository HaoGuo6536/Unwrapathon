import { request } from './client'
import type { Citation } from './types'

// Hand-written mirrors of comparison/contracts.py; external evidence stays outside run.json.
export type ComparisonScope = 'topic' | 'theme'
export const GAMEPLAY_SCOPE_VERSION = 'mechanics-direct-examples-v3'
export const GAMEPLAY_PROFILE_EXTRACTOR_VERSION = 'member-spans-direct-mechanics-v4'
export const GAME_INSPIRED_PROPOSAL_VERSION = 'game-inspired-proposal-v2'
export type ComparisonEligibility = 'mechanics_balance' | 'technical_defect' | 'unclear'
export interface ComparisonContext {
  available: boolean; reason: string | null; run_hash: string | null; source_type: string | null; scope_version: string
}
export interface ProblemProfile {
  profile_id: string; symptom: string; mechanic: string; context: string; unknowns: string[]
  // Missing only on preserved jobs from the earlier technical-comparison prototype.
  observed_behavior?: string; eligibility?: ComparisonEligibility; eligibility_reason?: string; scope_version?: string; extractor_version?: string
  detail_basis?: 'review' | 'developer_context'; developer_context?: string
  citations: Citation[]; support_count: number; single_report: boolean
  specificity: 'specific' | 'insufficient_detail'
  sample_coverage: { eligible_records: number; sampled_records: number; omitted_records: number; truncated_records: number }
}
export interface ComparisonCitation {
  source_id: string; text_hash: string; app_id: number; role: 'candidate_problem' | 'intervention' | 'outcome' | 'rationale' | 'design_goal' | 'approach'
  start: number; end: number; quote: string
}
export interface ComparisonDocument {
  source_id: string; app_id: number; url: string; publisher: 'developer' | 'unknown' | 'press'
  publisher_basis: string; title: string; published_at: number | null; fetched_at: number
  release_at: number | null; version: string | null; branch: string | null; raw_hash: string
  text_hash: string; text: string; extractor_version: string; truncated: boolean
}
export interface InterventionCase {
  case_id: string; app_id: number; game_name: string; problem: string | null; change: string | null; rationale: string | null
  // Absent only on historical jobs, whose old labels are preserved rather than upgraded.
  example_type?: 'documented_change' | 'documented_approach'
  evidence_basis?: 'reported_problem' | 'design_goal' | 'documented_approach'
  mechanic_fit?: 'central_mechanic' | 'abstract_only' | 'unclear'
  design_goal?: string | null; approach?: string | null
  mechanism_mapping?: string; design_tradeoff?: string; eligibility?: ComparisonEligibility; eligibility_reason?: string
  before_value: string | null; after_value: string | null; relevance: string; material_mismatches: string[]
  citations: ComparisonCitation[]; attribution: 'passed' | 'failed'; semantic_support: 'supported' | 'uncertain' | 'unsupported'
  outcome_status: 'unknown' | 'developer_reported'; outcome_statement: string | null; limitations: string[]
  hypothesis: string; experiment: string; measurement: string
}
export interface ComparisonResult {
  problem: ProblemProfile; refinement: string; cases: InterventionCase[]; documents: ComparisonDocument[]
  diagnostics: string[]; limitations: string[]
  coverage: { queries: { query?: string; queries?: string[] | null; call_id?: string; results: number; engine_failures?: string[] }[]; candidate_games: number
    document_targets: number; fetched_documents: number; omitted_sections: number
    search_provider?: string; provider_internal_counts_known?: boolean }
  budgets: { source_operations: number; model_requests: number; input_tokens: number; output_tokens: number; elapsed_seconds: number
    search_requests?: number; search_tool_calls?: number }
  model: string; prompt_version: string; extractor_version: string; status: 'completed' | 'partial' | 'no_match'
  input_fingerprint: string; source_manifest: Record<string, string>
}
export interface GameInspiredProposal {
  proposal_id: string; profile_id: string; proposal_version: string
  game_name: string; inspiration: string; mechanic_relation: 'direct' | 'broader'
  proposed_change: string; rationale: string; tradeoffs: string[]; experiment: string; measurement: string
  evidence_status: 'unverified_game_inspiration'; outcome_status: 'unknown'
}
export interface ComparisonJob {
  id: string; dataset: string; scope_kind: ComparisonScope; scope_id: string; run_hash: string
  state: 'running' | 'needs_selection' | 'completed' | 'failed' | 'cancelled' | 'interrupted'
  stage: string; reason: string | null; error: string | null; profiles: ProblemProfile[]
  result: ComparisonResult | null; stale: boolean; cached: boolean; created_at: number; updated_at: number
  profile_job_id?: string | null
  historical?: boolean
  kind?: 'extraction' | 'refinement' | 'discovery' | 'automatic' | 'proposal'
  proposal?: GameInspiredProposal | null
  selection_mode?: 'automatic' | 'manual'
  profile_stage_completed?: boolean
  selection?: { mode: 'automatic'; profile_id: string; profile_sha256: string; policy: string; human_confirmed: false }
  budgets?: Partial<ComparisonResult['budgets']>
  stage_budgets?: { extraction?: Partial<ComparisonResult['budgets']>; discovery?: Partial<ComparisonResult['budgets']> }
}
export interface ComparisonRequest {
  dataset: string; scope_kind: ComparisonScope; scope_id: string; expected_run_hash: string
  profile_job_id?: string; profile_id?: string; confirmed?: boolean; refinement?: string; refresh?: boolean
  refine_profile?: boolean
  auto_compare?: boolean
  proposal_only?: boolean
}
export const getComparisonContext = (dataset: string, scope_kind: ComparisonScope, scope_id: string, signal?: AbortSignal) =>
  request<ComparisonContext>(`/comparisons/context?${new URLSearchParams({ dataset, scope_kind, scope_id })}`, { signal })
export const submitComparison = (body: ComparisonRequest, signal?: AbortSignal) => request<ComparisonJob>('/comparisons', {
  method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), signal,
})
export const getComparison = (id: string, signal?: AbortSignal) => request<ComparisonJob>(`/comparisons/${encodeURIComponent(id)}`, { signal })
export const cancelComparison = (id: string, signal?: AbortSignal) => request<ComparisonJob>(`/comparisons/${encodeURIComponent(id)}`, {
  method: 'DELETE', headers: { 'Content-Type': 'application/json' }, body: '{}', signal,
})
