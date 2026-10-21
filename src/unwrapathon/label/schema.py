"""Static D4 output schema; presentation limits are warnings, not badge gates."""

import math

from unwrapathon.contracts import ThemeLabel

THEME_LABEL_SCHEMA = {
    "type": "object",
    "properties": {
        "label": {"type": "string"},
        "summary": {"type": "string"},
        "citations": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"record_id": {"type": "string"}, "quote": {"type": "string"}},
                "required": ["record_id", "quote"],
                "additionalProperties": False,
            },
        },
        "confidence": {"type": "number"},
    },
    "required": ["label", "summary", "citations", "confidence"],
    "additionalProperties": False,
}


def check_label_limits(label: ThemeLabel) -> list[str]:
    warnings = []
    if len(label.label.split()) > 8:
        warnings.append("label exceeds 8 words")
    if len(label.summary.split()) > 60:
        warnings.append("summary exceeds 60 words")
    if not 3 <= len(label.citations) <= 5:
        warnings.append("citations must contain 3–5 items")
    if not math.isfinite(label.confidence) or not 0 <= label.confidence <= 1:
        warnings.append("confidence must be in [0, 1]")
    return warnings


ASPECT_BATCH_SCHEMA = {
    "type": "object",
    "properties": {
        "reviews": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "record_id": {"type": "string"},
                    "points": {
                        "type": "array", "minItems": 1,
                        "items": {
                            "type": "object",
                            "properties": {
                                "span": {"type": "string", "minLength": 1},
                                "polarity": {"type": "string", "enum": [
                                    "positive", "negative", "neutral", "mixed"]},
                                "gist": {"type": "string", "minLength": 1},
                            },
                            "required": ["span", "polarity", "gist"],
                            "additionalProperties": False,
                        },
                    },
                },
                "required": ["record_id", "points"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["reviews"],
    "additionalProperties": False,
}
