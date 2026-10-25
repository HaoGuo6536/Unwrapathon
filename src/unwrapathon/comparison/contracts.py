"""Comparison-only contracts. External evidence never enters review membership."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SCOPE_VERSION = "mechanics-direct-examples-v3"
PROMPT_VERSION = "steam-direct-mechanics-v7"
EXTRACTOR_VERSION = "member-spans-direct-mechanics-v4"
SOURCE_EXTRACTOR_VERSION = "steam-structured-v7"
AUTOMATIC_SELECTION_POLICY = "support_count_desc_profile_id_asc-v1"
AUTOMATIC_WORKFLOW_VERSION = "automatic-complaint-proposal-v3"
PROPOSAL_VERSION = "game-inspired-proposal-v2"


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LocalCitation(StrictModel):
    record_id: str
    quote: str = Field(min_length=25, max_length=2000)


class ProfileDraft(StrictModel):
    symptom: str = Field(max_length=500)
    mechanic: str = Field(max_length=500)
    context: str = Field(max_length=500)
    observed_behavior: str = Field(max_length=500)
    eligibility: Literal["mechanics_balance", "technical_defect", "unclear"]
    eligibility_reason: str = Field(min_length=1, max_length=700)
    detail_basis: Literal["review", "developer_context"]
    unknowns: list[str]
    citations: list[LocalCitation] = Field(min_length=1, max_length=10)
    specificity: Literal["specific", "insufficient_detail"]


class ProfileResponse(StrictModel):
    profiles: list[ProfileDraft] = Field(max_length=3)


class ProfileSelectionDraft(StrictModel):
    """Private model wire format; public profiles still contain exact quotations."""

    symptom: str = Field(max_length=500)
    mechanic: str = Field(max_length=500)
    context: str = Field(max_length=500)
    observed_behavior: str = Field(max_length=500)
    eligibility: Literal["mechanics_balance", "technical_defect", "unclear"]
    eligibility_reason: str = Field(min_length=1, max_length=700)
    detail_basis: Literal["review", "developer_context"]
    unknowns: list[str]
    span_ids: list[str] = Field(min_length=1, max_length=10)
    specificity: Literal["specific", "insufficient_detail"]


class ProfileSelectionResponse(StrictModel):
    profiles: list[ProfileSelectionDraft] = Field(max_length=3)


class GameInspiredDraft(StrictModel):
    game_name: str = Field(min_length=1, max_length=150,
        description="Title of the OTHER game providing the design inspiration. Never the current/target game's title.")
    inspiration: str = Field(min_length=1, max_length=700,
        description="Narrative describing the inspiring design or approach in game_name, qualified as unverified model knowledge; not a title.")
    mechanic_relation: Literal["direct", "broader"]
    proposed_change: str = Field(min_length=1, max_length=900)
    rationale: str = Field(min_length=1, max_length=700)
    tradeoffs: list[str] = Field(min_length=1, max_length=5)
    experiment: str = Field(min_length=1, max_length=700)
    measurement: str = Field(min_length=1, max_length=500)


class GameInspiredProposal(GameInspiredDraft):
    proposal_id: str
    profile_id: str
    proposal_version: str = PROPOSAL_VERSION
    evidence_status: Literal["unverified_game_inspiration"] = "unverified_game_inspiration"
    outcome_status: Literal["unknown"] = "unknown"


class AutomaticProfileSelection(ProfileSelectionDraft):
    proposal: GameInspiredDraft | None


class AutomaticProfileResponse(StrictModel):
    profiles: list[AutomaticProfileSelection] = Field(max_length=3)


class ProblemProfile(ProfileDraft):
    profile_id: str
    dataset: str
    run_hash: str
    input_fingerprint: str
    scope_kind: Literal["topic", "theme"]
    scope_id: str
    support_count: int
    single_report: bool
    sample_coverage: dict[str, int]
    extractor_version: str = EXTRACTOR_VERSION
    scope_version: str = SCOPE_VERSION
    developer_context: str = ""


class ExternalDocument(StrictModel):
    source_id: str
    app_id: int
    url: str
    publisher: Literal["developer", "unknown", "press"]
    publisher_basis: str
    publisher_identity_hash: str | None = None
    title: str
    published_at: float | None = None
    fetched_at: float
    release_at: float | None = None
    version: str | None = None
    branch: str | None = None
    raw_hash: str
    text_hash: str
    text: str
    extractor_version: str
    truncated: bool = False


class SourceCitation(StrictModel):
    source_id: str
    text_hash: str
    app_id: int
    role: Literal["candidate_problem", "intervention", "design_goal", "approach", "rationale", "outcome"]
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    quote: str = Field(min_length=10, max_length=3000)


class CaseDraft(StrictModel):
    app_id: int = Field(gt=0)
    game_name: str
    example_type: Literal["documented_change", "documented_approach"]
    evidence_basis: Literal["reported_problem", "design_goal", "documented_approach"]
    problem: str | None
    change: str | None
    design_goal: str | None
    approach: str | None
    rationale: str | None
    eligibility: Literal["mechanics_balance", "technical_defect", "unclear"]
    eligibility_reason: str = Field(min_length=1)
    mechanic_fit: Literal["central_mechanic", "abstract_only", "unclear"]
    mechanism_mapping: str = Field(min_length=1)
    design_tradeoff: str = Field(min_length=1)
    before_value: str | None
    after_value: str | None
    relevance: str
    material_mismatches: list[str]
    citations: list[SourceCitation] = Field(min_length=1, max_length=8)
    semantic_support: Literal["supported", "uncertain", "unsupported"]
    outcome_status: Literal["unknown", "developer_reported"]
    outcome_statement: str | None
    # Model must distinguish a later observation from a patch's assertion of a fix.
    outcome_is_subsequent_observation: bool
    limitations: list[str]
    hypothesis: str
    experiment: str
    measurement: str


class Assessment(StrictModel):
    cases: list[CaseDraft] = Field(max_length=3)
    limitations: list[str]


class InterventionCase(CaseDraft):
    case_id: str
    attribution: Literal["passed", "failed"]


class ComparisonResult(StrictModel):
    problem: ProblemProfile
    refinement: str
    cases: list[InterventionCase]
    documents: list[ExternalDocument]
    diagnostics: list[str]
    limitations: list[str]
    coverage: dict
    budgets: dict
    model: str
    prompt_version: str = PROMPT_VERSION
    scope_version: str = SCOPE_VERSION
    extractor_version: str = SOURCE_EXTRACTOR_VERSION
    status: Literal["completed", "partial", "no_match"]
    input_fingerprint: str
    source_manifest: dict[str, str]
    result_fingerprint: str | None = None
    settings: dict = Field(default_factory=dict)


class ComparisonRequest(StrictModel):
    dataset: str = Field(pattern=r"^[a-z0-9_]{1,64}$")
    scope_kind: Literal["topic", "theme"]
    scope_id: str = Field(min_length=1, max_length=200)
    expected_run_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    profile_job_id: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")
    profile_id: str | None = Field(default=None, max_length=100)
    confirmed: bool = False
    refinement: str = Field(default="", max_length=1500)
    refresh: bool = False
    refine_profile: bool = False
    auto_compare: bool = False
    proposal_only: bool = False


def discovery_block(profile):
    """Scope/specificity are gates; developer context cannot manufacture review evidence."""
    if profile.scope_version != SCOPE_VERSION or profile.extractor_version != EXTRACTOR_VERSION:
        return "historical_scope", "This profile belongs to an older comparison scope; extract current gameplay-design profiles."
    if profile.detail_basis == "developer_context" and not profile.developer_context.strip():
        return "eligibility_unclear", "Developer-sourced design details require their original developer context."
    if profile.eligibility == "technical_defect":
        return "technical_defect", "Technical defects are outside gameplay-mechanics and balancing comparisons."
    if profile.eligibility != "mechanics_balance":
        return "eligibility_unclear", "The review evidence does not yet establish a gameplay-system or balancing problem."
    if profile.specificity != "specific" or not all(
        value.strip() for value in (profile.symptom, profile.mechanic, profile.observed_behavior)
    ):
        return "insufficient_detail", "More grounded gameplay-system and player-behavior detail is needed before discovery."
    return None
