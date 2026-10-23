"""S8.1: pure attribution of word-aligned fragments, never of stitched meaning."""

import unicodedata
from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from uuid import UUID

from unwrapathon.config import Settings
from unwrapathon.contracts import (
    Citation,
    CitationFailure,
    FailureReason,
    Verdict,
    VerificationResult,
)
from unwrapathon.verify.matching import match_normalise


def _occurrences(text: str, part: str):
    start = text.find(part)
    while start >= 0:
        yield start
        start = text.find(part, start + 1)


def _word_character(char: str) -> bool:
    # A combining mark belongs to the letter before it.
    return char.isalnum() or char == "_" or unicodedata.category(char).startswith("M")


def _inside_word(text: str, index: int) -> bool:
    # An apostrophe or hyphen between word characters joins one word: cutting "I can" from
    # "I can't" (or "stop ads" from "non-stop ads") would flip or change the meaning.
    char = text[index]
    return _word_character(char) or (char in "'-‐‑" and 0 < index < len(text) - 1
                                     and _word_character(text[index - 1])
                                     and _word_character(text[index + 1]))


def _aligned(text: str, start: int, length: int) -> bool:
    end = start + length
    return ((start == 0 or not _inside_word(text, start - 1))
            and (end == len(text) or not _inside_word(text, end)))


def _aligned_member(quote: str, raw: str, spans: Sequence[str]) -> bool:
    # A separate aligned occurrence outside the member scope cannot rescue a cut.
    # Check raw context too: a malformed span could itself begin halfway through a word.
    for span in spans:
        for offset in _occurrences(span, quote):
            if _aligned(span, offset, len(quote)) and any(
                    _aligned(raw, start + offset, len(quote)) for start in _occurrences(raw, span)):
                return True
    return False


def verify_fragments(fragments: Sequence[Citation], pool_ids: Collection[str],
                     raw_texts: Mapping[str, str], member_spans: Mapping[str, Sequence[str]], *,
                     min_words: int = 3) -> VerificationResult:
    """First failure per fragment, in S8.1 order; the caller applies the window to pool_ids."""
    if type(min_words) is not int or min_words < 1:
        raise ValueError("min_words must be a positive integer")
    failures = []
    for fragment in fragments:
        rid = fragment.record_id
        try:
            UUID(rid)
            known = rid in raw_texts
        except (ValueError, TypeError, AttributeError):
            known = False
        quote = match_normalise(fragment.quote)
        raw = match_normalise(raw_texts[rid]) if known else ""
        spans = [match_normalise(span).strip() for span in member_spans.get(rid, ())]
        if not known:
            reason = FailureReason.ID_UNKNOWN
        elif rid not in pool_ids:
            reason = FailureReason.ID_NOT_IN_THEME
        elif sum(any(char.isalpha() for char in word) for word in quote.split()) < min_words:
            reason = FailureReason.FRAGMENT_TOO_SHORT
        elif quote not in raw:
            reason = FailureReason.QUOTE_NOT_VERBATIM
        elif not any(quote.strip() in span for span in spans):
            reason = FailureReason.OUTSIDE_MEMBER_SPAN
        elif not _aligned_member(quote.strip(), raw, spans):
            reason = FailureReason.NOT_WORD_ALIGNED
        else:
            continue
        failures.append(CitationFailure(record_id=rid, quote=fragment.quote, reason=reason))
    checked = len(fragments)
    passed = checked - len(failures)
    verdict = (Verdict.VERIFIED if not failures and passed >= Settings().citations_min
               else Verdict.PARTIAL if passed else Verdict.REJECTED)
    counts = Counter(f.reason for f in failures)
    details = ", ".join(f"{reason.value}×{counts[reason]}" for reason in FailureReason if counts[reason])
    if not checked:
        details = "no fragments"
    return VerificationResult(verdict=verdict, checked=checked, passed=passed, failures=failures,
                              explanation=f"{passed}/{checked} passed" + (f"; {details}" if details else ""))
