"""Provider isolation, one-round label vectors and bounded request/cache behavior."""

import asyncio
import json
import subprocess
import sys
from dataclasses import replace

import numpy as np
import pytest
from test_groups import Vectors, group_inputs  # noqa: F401 -- shared stage fixture.
from test_label import dataset, payload  # noqa: F401 -- shared evidence fixture.

from unwrapathon.config import Settings
from unwrapathon.contracts import Theme, ThemeLabel, Verdict, VerificationResult
from unwrapathon.embed.cache import EmbeddingCache
from unwrapathon.embed.openai_model import ENCODING_SCHEME, MODEL
from unwrapathon.group.stage import _CachedGroupEmbedder
from unwrapathon.label.cache import cache_key, read_cached_request, write_cached
from unwrapathon.label.client import CallResult
from unwrapathon.label.models import LabelAttempt
from unwrapathon.label.purity_judge import request_kwargs
from unwrapathon.themes.groups import label_vectors


def test_response_cache_import_does_not_load_provider_sdks():
    code = ("import sys, unwrapathon.label.cache; "
            "print([name for name in ('anthropic','openai','google.genai') if name in sys.modules])")
    result = subprocess.run([sys.executable, "-c", code], check=True, capture_output=True, text=True)
    assert result.stdout.strip() == "[]"


def test_openai_provider_does_not_load_other_sdks():
    code = ("import sys; from unwrapathon.label.client import _sdk; _sdk('openai'); "
            "print([name for name in ('anthropic','google.genai') if name in sys.modules])")
    result = subprocess.run([sys.executable, "-c", code], check=True, capture_output=True, text=True)
    assert result.stdout.strip() == "[]"


class Encoder:
    model_name = MODEL
    encoding_scheme = ENCODING_SCHEME
    dim = 3

    def __init__(self):
        self.calls = []

    def load(self):
        pass

    def encode(self, texts):
        self.calls.append(list(texts))
        vectors = {"a": [1., 0., 0.], "b": [0., 1., 0.],
                   "a. detail": [.8, .2, 0.], "b. detail": [.2, .8, 0.]}
        return np.asarray([vectors[text] for text in texts], dtype=np.float32)


def test_both_label_views_share_one_cache_fill_and_preserve_vectors(tmp_path, monkeypatch):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    themes = [Theme(theme_id=name, member_block_ids=[], member_record_ids=[],
                    label=ThemeLabel(label=name, summary="detail", citations=[], confidence=.9),
                    verification=VerificationResult(verdict=Verdict.VERIFIED, checked=3,
                                                    passed=3, explanation="fixture")) for name in "ab"]
    corpus = np.concatenate([np.eye(3), -np.eye(3)])
    old_encoder = Encoder()
    expected, expected_mask = label_vectors(themes, old_encoder, corpus)
    encoder = Encoder()
    cache = EmbeddingCache(MODEL, encoding_scheme=ENCODING_SCHEME)
    wrapped = _CachedGroupEmbedder(encoder, cache)
    actual, mask = label_vectors(themes, wrapped, corpus)
    assert encoder.calls == [["a", "b", "a. detail", "b. detail"]]
    np.testing.assert_array_equal(actual, expected)
    np.testing.assert_array_equal(mask, expected_mask)
    again, _ = label_vectors(themes, wrapped, corpus)
    np.testing.assert_array_equal(again, expected)
    assert len(encoder.calls) == 1
    assert old_encoder.calls == [["a", "b"], ["a. detail", "b. detail"]]


@pytest.mark.parametrize("error,refusal,usable", [
    (None, None, True), ("unparseable output", None, False), (None, "safety", False),
])
def test_smaller_budget_reuses_only_successful_legacy_answers(tmp_path, monkeypatch,
                                                            error, refusal, usable):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))
    kwargs = {"provider": "openai", "model": "fixture", "system": "rules", "user": "evidence",
              "schema": {"required": []}, "effort": "low", "max_tokens": 4096}
    old_key = cache_key(**{**kwargs, "max_tokens": 16000})
    assert old_key != cache_key(**kwargs)
    label = ThemeLabel(label="topic", summary="detail", citations=[], confidence=.8)
    write_cached(old_key, CallResult(parsed=label, error=error, refusal_category=refusal, api_calls=1))
    result = read_cached_request(kwargs)
    assert (result is not None) is usable
    if result is not None:
        assert result.api_calls == 0 and result.parsed == label


def test_theme_and_purity_send_their_own_openai_budgets(request, monkeypatch):
    from unwrapathon.label import run

    records, theme, _ = request.getfixturevalue("dataset")
    monkeypatch.setenv("OPENAI_API_KEY", "test-only")
    captured = []

    async def answer(client, **kwargs):
        captured.append(kwargs)
        return CallResult(parsed=ThemeLabel.model_validate(payload(records)), api_calls=1)

    monkeypatch.setattr(run, "acall_structured", answer)
    settings = replace(Settings(), min_records=3, label_max_output_tokens=3072,
                       theme_purity_max_output_tokens=2048)
    attempts = asyncio.run(run.label_themes("labels", settings, provider="openai", client=object()))
    assert attempts[-1].verification.verdict is Verdict.VERIFIED
    assert captured and all(row["max_tokens"] == 3072 for row in captured)
    theme.label = attempts[-1].label
    judge = request_kwargs(theme, [{"id": "opaque", "text": "feedback"}], settings, provider="openai")
    assert judge["max_tokens"] == 2048
    assert request_kwargs(theme, [], settings, provider="gemini")["max_tokens"] == 16000
    assert json.loads(judge["user"])["blocks"][0]["id"] == "opaque"


def test_topic_cap_does_not_erase_request_accounting(request, monkeypatch):
    from unwrapathon.group import stage

    request.getfixturevalue("group_inputs")
    sent = []

    async def label(groups, *args, **kwargs):
        for group in groups:
            sent.append(group.group_id)
            group.label_attempts = [LabelAttempt(
                theme_id=group.group_id, attempt=1, model_requested="fixture", api_calls=1,
                verification=VerificationResult(verdict=Verdict.VERIFIED, checked=3,
                                                passed=3, explanation="fixture"))]
        return groups

    def cap(groups, *args, **kwargs):
        return [g.model_copy(update={"label_attempts": []}) for g in groups], {"cap": 10}

    monkeypatch.setattr(stage, "label_groups", label)
    monkeypatch.setattr(stage, "cap_topics", cap)
    stats = stage.run_stage("fixture", Settings(), offline=True,
                            embedder=Vectors([[1, 0], [0, 1]]))
    assert sent and stats["api_calls"] == len(sent)
