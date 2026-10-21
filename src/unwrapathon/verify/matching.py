"""The three permitted S8 normalisations for verbatim citation matching."""

import re
import unicodedata

_QUOTE_TRANSLATION = str.maketrans({
    **dict.fromkeys("\u2018\u2019\u201a\u201b", "'"),
    **dict.fromkeys("\u201c\u201d\u201e\u201f", '"'),
})


def match_normalise(s: str) -> str:
    """Apply NFC, straighten curly quotes, and collapse whitespace; nothing else."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", s).translate(_QUOTE_TRANSLATION))
