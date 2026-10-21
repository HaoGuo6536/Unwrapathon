"""Pure citation verification: the only code allowed to set the ✓ badge.

UT-DOM's src/knowledge/egks/evidence_verifier.py:173–222 keyword/negation
heuristics are deliberately not reproduced (SPEC-001 §4.3).
"""

from collections import Counter
from collections.abc import Collection, Mapping
from uuid import UUID

from unwrapathon.config import Settings
from unwrapathon.contracts import (
    CitationFailure,
    EvidenceRecord,
    FailureReason,
    Theme,
    ThemeLabel,
    Verdict,
    VerificationResult,
)
from unwrapathon.verify.matching import match_normalise


def verify(label: ThemeLabel, member_record_ids: Collection[str],
           raw_texts: Mapping[str, str]) -> VerificationResult:
    """Check citations in order without I/O or mutation; dataset IDs stay literal."""
    settings = Settings()
    failures = []
    for citation in label.citations:
        record_id = citation.record_id
        try:
            UUID(record_id)
            known = record_id in raw_texts
        except (ValueError, TypeError, AttributeError):  # never crash on model output
            known = False
        if not known:
            reason = FailureReason.ID_UNKNOWN
        elif record_id not in member_record_ids:
            reason = FailureReason.ID_NOT_IN_THEME
        elif len(quote := match_normalise(citation.quote)) < settings.quote_min_chars:
            reason = FailureReason.QUOTE_TOO_SHORT
        elif quote not in match_normalise(raw_texts[record_id]):
            reason = FailureReason.QUOTE_NOT_VERBATIM
        else:
            continue
        failures.append(CitationFailure(record_id=str(record_id), quote=str(citation.quote),
                                        reason=reason))
    checked = len(label.citations)
    passed = checked - len(failures)
    verdict = (Verdict.VERIFIED if not failures and passed >= settings.citations_min
               else Verdict.PARTIAL if passed >= 1 else Verdict.REJECTED)
    counts = Counter(failure.reason for failure in failures)
    details = ", ".join(f"{reason.value}×{counts[reason]}" for reason in FailureReason if counts[reason])
    if not checked:
        details = "no citations"
    explanation = f"{passed}/{checked} passed" + (f"; {details}" if details else "")
    return VerificationResult(verdict=verdict, checked=checked, passed=passed,
                              failures=failures, explanation=explanation)


def verify_theme(label: ThemeLabel, theme: Theme,
                 records: Mapping[str, EvidenceRecord]) -> VerificationResult:
    """Verify against theme membership and the entire dataset's original text."""
    return verify(label, theme.member_record_ids,
                  {record_id: record.content_raw for record_id, record in records.items()})
