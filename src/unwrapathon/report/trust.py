"""Explicit, hand-set theme trust formulas; never a learned scorer."""

from collections.abc import Mapping
from math import exp
from statistics import median
from urllib.parse import urlsplit

import numpy as np

from unwrapathon.config import Settings
from unwrapathon.contracts import (
    EvidenceRecord,
    SourceType,
    Theme,
    TrustBreakdown,
    VerificationResult,
)
from unwrapathon.ingest.near_dupe import is_countable

TRUST_LABEL = "heuristic trust (hand-set weights)"
TRUST_FORMULAS = {
    "source_reliability": "Mean source constant: Twitter/Kaggle .8, app store .7, Steam .7, Reddit .6, YouTube .5",
    "temporal_freshness": "exp(-median member age in days / 30), relative to dataset latest countable record",
    "corroboration": "1 - exp(-distinct countable member records / 20)",
    "citation_quality": "Final verification passed / checked; zero if unlabelled or unchecked",
    "internal_consistency": "Mean member-block cosine to centroid, clipped to [0, 1]",
    "provenance_integrity": "Share of member records with an https source URI and host; no network check",
}
# Contrast with UT-DOM src/knowledge/egks/trust_scorer.py:43–50 (citation quality weighted 0.1 there, 0.3 here; SPEC-001 §4.4).
TRUST_WEIGHTS = dict(zip(TRUST_FORMULAS, Settings().trust_weights, strict=True))


def _https_host(uri: str) -> bool:
    try:
        parsed = urlsplit(uri)
        return parsed.scheme == "https" and bool(parsed.hostname)
    except ValueError:
        return False


def trust_breakdown(
    theme: Theme, records: Mapping[str, EvidenceRecord],
    verification: VerificationResult | None, source_type: SourceType | str,
    latest_ts: float | None, *, block_embeddings: Mapping[str, np.ndarray] | None = None,
) -> TrustBreakdown:
    """All member records contribute except corroboration, which excludes near-dupes.

    Missing embedding artifacts yield zero consistency, not invented similarity.
    Empty themes have zero evidence-based dimensions.
    """
    settings = Settings()
    members = [records[rid] for rid in dict.fromkeys(theme.member_record_ids)]
    reliability = settings.source_reliability
    source = sum(reliability.get(r.source_type, reliability.get(source_type, 0.0)) for r in members)
    age = (max(0.0, latest_ts - median(r.timestamp_source for r in members)) / 86400
           if members and latest_ts is not None else None)
    consistency = 0.0
    if theme.member_block_ids and theme.centroid and block_embeddings:
        vectors = np.asarray([block_embeddings[bid] for bid in theme.member_block_ids], dtype=float)
        centroid = np.asarray(theme.centroid, dtype=float)
        if vectors.ndim != 2 or vectors.shape[1] != len(centroid):
            raise ValueError(f"Embedding/centroid dimension mismatch for {theme.theme_id}")
        denominator = np.linalg.norm(vectors, axis=1) * np.linalg.norm(centroid)
        cosines = np.divide(vectors @ centroid, denominator,
                            out=np.zeros(len(vectors)), where=denominator > 0)
        consistency = float(np.clip(cosines.mean(), 0, 1))
    values = {
        "source_reliability": source / len(members) if members else 0.0,
        "temporal_freshness": exp(-age / settings.freshness_days) if age is not None else 0.0,
        "corroboration": 1 - exp(-sum(is_countable(r) for r in members) / settings.corroboration_scale),
        "citation_quality": (verification.passed / verification.checked
                             if verification is not None and verification.checked > 0 else 0.0),
        "internal_consistency": consistency,
        "provenance_integrity": sum(_https_host(r.source_uri) for r in members) / len(members)
        if members else 0.0,
    }
    return TrustBreakdown(**values, total=sum(values[key] * weight
                                             for key, weight in TRUST_WEIGHTS.items()))
