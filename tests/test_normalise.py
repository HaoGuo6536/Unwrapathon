"""Normalisation keeps evidence-readable punctuation and paragraph boundaries."""

import pytest

from unwrapathon.ingest.normalise import normalise


def test_nfc() -> None:
    assert normalise("Cafe\u0301") == "Café"


def test_zero_width_stripped() -> None:
    assert normalise("a\u200bb\u200cc\u200dd\u2060e\ufefff") == "abcdef"


def test_paragraph_breaks_kept() -> None:
    assert normalise("  First\t line\r\nnext.\r\n \t\r\n\rLast.  ") == "First line next.\n\nLast."


def test_case_and_punctuation_kept() -> None:
    assert normalise("  “WHY?” It’s Broken! 🎵  ") == "“WHY?” It’s Broken! 🎵"


@pytest.mark.parametrize("whitespace", ["\xa0", "\v", "\f", " \t\xa0\v\f "])
def test_non_newline_whitespace_collapsed(whitespace: str) -> None:
    assert normalise(f"{whitespace}a{whitespace}b{whitespace}") == "a b"
    assert normalise(f"a\n{whitespace}\nb") == "a\n\nb"
    assert normalise(f"a{whitespace}\nb") == "a b"


@pytest.mark.parametrize("text", ["", " \t\r\n", "A\rB", "a\n\n\nb", "e\u200b\u0301",
                                     "a\n\xa0\nb", "a\v\fb"])
def test_idempotent(text: str) -> None:
    assert normalise(normalise(text)) == normalise(text)
