"""Normalise review text without losing case, punctuation, or paragraphs."""

import re
import unicodedata

# Stripping U+200C/U+200D is lossy for emoji ZWJ sequences and some scripts;
# accepted because content_raw preserves the original text.
_ZERO_WIDTH = str.maketrans("", "", "\u200b\u200c\u200d\u2060\ufeff")


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFC", text).translate(_ZERO_WIDTH)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # [assumed: SPEC-001 S1 "collapse whitespace" read as all non-newline whitespace]
    text = re.sub(r"[^\S\n]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{2,}", "\n\n", text)
    text = re.sub(r"(?<!\n)\n(?!\n)", " ", text)
    return unicodedata.normalize("NFC", text.strip())
