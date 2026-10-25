"""Pure comparison attribution checks. No model, I/O, or outcome inference."""

import hashlib

from unwrapathon.verify.matching import match_normalise


def verify_profile(profile, member_spans):
    """A countable member's one contiguous span must support each citation."""
    failures = []
    if profile.eligibility == "mechanics_balance" and profile.specificity == "specific" and not all(
        value.strip() for value in (profile.symptom, profile.mechanic, profile.observed_behavior)
    ):
        failures.append("specific mechanics profile lacks reported experience, system or behavior")
    for citation in profile.citations:
        quote = match_normalise(citation.quote)
        if len(quote) < 25:
            failures.append(f"{citation.record_id}: quote too short ({len(quote)} characters; minimum 25)")
        elif citation.record_id not in member_spans:
            failures.append(f"{citation.record_id}: unknown countable record")
        elif not any(
            quote in match_normalise(span) for span in member_spans.get(citation.record_id, [])
        ):
            failures.append(f"{citation.record_id}: quote outside countable member span")
    return failures


def verify_case(case, documents, *, current_app_ids=(), supplied_spans=None):
    """Return reasons; publication requires roles matching the declared example/basis.

    Offsets refer to one immutable extracted document, not a concatenated prompt.
    Semantic interpretation is explicitly a separate model judgement.
    """
    failures, roles = [], set()
    if case.app_id in current_app_ids:
        failures.append("candidate is the current game")
    for citation in case.citations:
        doc = documents.get(citation.source_id)
        reason = None
        if doc is None or doc.source_id != citation.source_id:
            reason = "unknown source identity"
        elif doc.app_id != case.app_id or citation.app_id != case.app_id:
            reason = "cross-app citation"
        elif doc.publisher != "developer" or not doc.publisher_basis:
            reason = "evidence role requires a documented developer source"
        elif (hashlib.sha256(doc.text.encode()).hexdigest() != doc.text_hash
              or citation.text_hash != doc.text_hash):
            reason = "stale snapshot hash"
        elif not 0 <= citation.start < citation.end <= len(doc.text):
            reason = "invalid span boundaries"
        elif (supplied_spans is not None and not any(
                left <= citation.start < citation.end <= right
                for left, right in supplied_spans.get(doc.source_id, []))):
            reason = "span was not supplied for assessment"
        elif (match_normalise(doc.text[citation.start:citation.end]) != match_normalise(citation.quote)
              or len(match_normalise(citation.quote)) < 10):
            reason = "quote is not the exact contiguous span"
        elif citation.role not in {"candidate_problem", "intervention", "design_goal", "approach", "rationale", "outcome"}:
            reason = "invalid evidence role"
        if reason:
            failures.append(f"{citation.source_id}: {reason}")
        else:
            roles.add(citation.role)
    facts = {"candidate_problem": case.problem, "intervention": case.change,
             "design_goal": case.design_goal, "approach": case.approach, "rationale": case.rationale}
    for role, value in facts.items():
        if value is not None and (not value.strip() or role not in roles):
            failures.append(f"asserted {role} lacks nonempty text or matching source evidence")
        if role in roles and value is None:
            failures.append(f"{role} citation lacks its corresponding asserted field")
    if case.example_type == "documented_change":
        if not case.change or "intervention" not in roles:
            failures.append("documented change requires intervention evidence")
    elif case.example_type == "documented_approach":
        if not case.approach or "approach" not in roles:
            failures.append("documented approach requires approach evidence")
        if any(value is not None for value in (case.change, case.before_value, case.after_value)):
            failures.append("standing approach cannot assert a change or before/after values")
    else:
        failures.append("unknown example type")
    if case.evidence_basis == "reported_problem":
        if not case.problem or "candidate_problem" not in roles:
            failures.append("reported-problem basis requires acknowledged problem evidence")
    elif case.evidence_basis == "design_goal":
        if not case.design_goal or "design_goal" not in roles or case.problem is not None:
            failures.append("design-goal basis requires goal evidence and must not invent a reported problem")
    elif case.evidence_basis == "documented_approach":
        if not case.approach or "approach" not in roles or case.problem is not None or case.design_goal is not None:
            failures.append("approach basis requires documented mechanics without invented problems or goals")
    else:
        failures.append("unknown evidence basis")
    if case.semantic_support != "supported":
        failures.append("semantic similarity is not supported")
    if case.mechanic_fit != "central_mechanic":
        failures.append("same concrete central mechanic and compatible player-action context are not supported")
    if case.eligibility != "mechanics_balance":
        failures.append("candidate is not an eligible gameplay-mechanics or balancing intervention")
    if not case.mechanism_mapping.strip() or not case.design_tradeoff.strip():
        failures.append("missing qualified mechanism comparison or tradeoff interpretation")
    if case.rationale is not None and (not case.rationale.strip() or "rationale" not in roles):
        failures.append("developer rationale lacks explicit rationale evidence")
    if case.outcome_status == "developer_reported" and (
        "outcome" not in roles or not case.outcome_statement or not case.outcome_is_subsequent_observation
    ):
        failures.append("developer outcome lacks explicit subsequent observation")
    if case.outcome_status == "developer_reported":
        changes = {(c.source_id, c.start, c.end) for c in case.citations if c.role in {"intervention", "approach"}}
        outcomes = [c for c in case.citations if c.role == "outcome"]
        if any((c.source_id, c.start, c.end) in changes for c in outcomes):
            failures.append("change/approach wording cannot also serve as subsequent outcome evidence")
    return failures
