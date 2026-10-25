"""Provider adapters shared by theme labelling and the synchronous /ask path."""

import asyncio
import importlib
import inspect
import json
import math
import os
import time
from dataclasses import dataclass, field
from typing import Any

from unwrapathon.config import Settings, load_env
from unwrapathon.contracts import ThemeLabel
from unwrapathon.log import get_logger, log_fallback

logger = get_logger(__name__)
PROVIDERS = {"gemini", "anthropic", "openai"}
# Keywords OpenAI's strict JSON schema mode may reject; every caller validates them locally.
_OPENAI_DROPPED_KEYWORDS = {"minLength", "maxLength", "minItems", "maxItems"}
_SDK_MODULES = {"anthropic": "anthropic", "openai": "openai", "genai": "google.genai",
                "errors": "google.genai.errors", "types": "google.genai.types"}


def _sdk(name):
    """Import only the selected provider; retain the existing module aliases."""
    if name not in _SDK_MODULES:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module = globals().get(name)
    if module is None:
        module = importlib.import_module(_SDK_MODULES[name])
        globals()[name] = module
    return module


def __getattr__(name):
    return _sdk(name)


@dataclass
class CallResult:
    parsed: ThemeLabel | None = None
    stop_reason: str | None = None
    refusal_category: str | None = None
    model_served: str | None = None
    fell_back: bool = False
    usage: dict[str, Any] = field(default_factory=dict)
    error: str | None = None
    api_calls: int = 0


def resolve_provider(settings: Settings, provider: str | None = None) -> str:
    """OpenAI by default (PLAN-020 D1); without OPENAI_API_KEY, the existing Gemini path.

    That is configuration, not degradation, so it logs at INFO; stats record the provider.
    """
    provider = provider or settings.label_provider
    if provider not in PROVIDERS:
        raise ValueError(f"Unknown label provider: {provider}")
    if provider == "openai":
        load_env()
        if not os.environ.get("OPENAI_API_KEY"):
            logger.info("label provider: OPENAI_API_KEY is not set; using Gemini")
            return "gemini"
    return provider


def request_effort(settings: Settings, provider: str) -> str:
    """The per-provider effort that both the request and its cache key carry."""
    return settings.openai_reasoning_effort if provider == "openai" else settings.label_effort


def make_client(provider: str, settings: Settings):
    if provider not in PROVIDERS:
        raise ValueError(f"Unknown label provider: {provider}")
    load_env()
    if provider == "gemini":
        return _sdk("genai").Client(api_key=os.environ["GEMINI_API_KEY"])
    if provider == "openai":
        return _sdk("openai").AsyncOpenAI(max_retries=5)  # Honour Retry-After on 429/5xx.
    return _sdk("anthropic").AsyncAnthropic()


def make_sync_client(provider: str, settings: Settings):
    if provider not in PROVIDERS:
        raise ValueError(f"Unknown label provider: {provider}")
    load_env()
    if provider == "gemini":
        return _sdk("genai").Client(api_key=os.environ["GEMINI_API_KEY"])
    if provider == "openai":
        return _sdk("openai").OpenAI(max_retries=5)
    return _sdk("anthropic").Anthropic()


def openai_schema(schema):
    """Drop keywords strict mode may reject; nested objects keep their required/extra rules."""
    if isinstance(schema, dict):
        return {key: openai_schema(value) for key, value in schema.items()
                if key not in _OPENAI_DROPPED_KEYWORDS}
    if isinstance(schema, list):
        return [openai_schema(value) for value in schema]
    return schema


def _get(obj, key, default=None):
    return obj.get(key, default) if isinstance(obj, dict) else getattr(obj, key, default)


def _name(value):
    return _get(value, "value", value)


def _dump(value):
    if value is None:
        return {}
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    return dict(value) if isinstance(value, dict) else vars(value).copy()


def _retry_delay(details) -> float | None:
    if isinstance(details, dict):
        if "retryDelay" in details:
            value = details["retryDelay"]
            try:
                delay = float(str(value).removesuffix("s"))
                if math.isfinite(delay) and delay >= 0:
                    if delay > 60.0:
                        logger.warning("Server retryDelay capped at 60 seconds")
                    return min(delay, 60.0)
            except (ValueError, TypeError):
                pass
        for value in details.values():
            if (delay := _retry_delay(value)) is not None:
                return delay
    elif isinstance(details, list):
        for value in details:
            if (delay := _retry_delay(value)) is not None:
                return delay
    return None


def _parse(text, schema) -> ThemeLabel:
    data = json.loads(text)
    # Shared contracts ignore extras; reject them here to enforce structured output.
    if not isinstance(data, dict) or set(data) != set(schema["required"]):
        raise ValueError("output properties do not match schema")
    citations = data.get("citations")
    if not isinstance(citations, list) or any(
        not isinstance(c, dict) or set(c) != {"record_id", "quote"} for c in citations
    ):
        raise ValueError("citation properties do not match schema")
    return ThemeLabel.model_validate(data, strict=True)


def _request(client, *, provider, model, system, user, schema, effort, max_tokens,
             thinking_level, asynchronous):
    if provider not in PROVIDERS:
        raise ValueError(f"Unknown label provider: {provider}")
    if provider == "openai":
        # The async and sync clients expose the same responses.create signature.
        return client.responses.create, {
            "model": model, "instructions": system, "input": user,
            "text": {"format": {"type": "json_schema", "name": "output",
                                "schema": openai_schema(schema), "strict": True}},
            "reasoning": {"effort": effort}, "max_output_tokens": max_tokens,
        }
    if provider == "gemini":
        types = _sdk("types")
        models = client.aio.models if asynchronous else client.models
        return models.generate_content, {
            "model": model, "contents": user,
            "config": types.GenerateContentConfig(
                system_instruction=system, response_mime_type="application/json",
                response_json_schema=schema,
                thinking_config=types.ThinkingConfig(thinking_level=thinking_level),
                max_output_tokens=max_tokens,
            ),
        }
    kwargs = {
        "model": model, "max_tokens": max_tokens, "thinking": {"type": "adaptive"},
        "output_config": {"effort": effort, "format": {
            "type": "json_schema", "schema": schema,
        }},
        "system": [{"type": "text", "text": system,
                    "cache_control": {"type": "ephemeral"}}],
        "messages": [{"role": "user", "content": user}],
    }
    if model.startswith("claude-opus-"):
        kwargs.update(betas=["server-side-fallback-2026-07-01"], fallbacks="default")
        return client.beta.messages.create, kwargs
    return client.messages.create, kwargs


def _backoff_delay(exc, provider, attempt):
    if (provider == "gemini" and isinstance(exc, _sdk("errors").APIError)
            and exc.code in {429, 503} and attempt < 4):
        delay = _retry_delay(exc.details)
        return delay if delay is not None else 2 ** (attempt + 1)
    return None


def _api_error(result, exc):
    # Never include SDK exception bodies: they may contain credentials or evidence.
    code = getattr(exc, "code", getattr(exc, "status_code", None))
    result.error = f"API error: {type(exc).__name__}" + (f" ({code})" if code else "")
    return result


def _map_response(result, response, *, provider, model, schema):
    try:
        if provider == "openai":
            result.model_served = _get(response, "model")
            usage = _get(response, "usage")
            result.usage = {
                "input_tokens": _get(usage, "input_tokens", 0) or 0,
                "output_tokens": _get(usage, "output_tokens", 0) or 0,
                "thoughts_tokens": _get(_get(usage, "output_tokens_details"), "reasoning_tokens", 0) or 0,
                "cache_read_input_tokens": _get(_get(usage, "input_tokens_details"), "cached_tokens", 0) or 0,
            }
            status = _get(response, "status")
            reason = _get(_get(response, "incomplete_details"), "reason")
            result.stop_reason = reason or status
            refusals = [_get(part, "refusal") for item in _get(response, "output", []) or []
                        for part in _get(item, "content", []) or [] if _get(part, "type") == "refusal"]
            if refusals or reason == "content_filter":
                result.refusal_category = "refusal" if refusals else "content_filter"
                return result
            text = None if reason == "max_output_tokens" else _get(response, "output_text")
        elif provider == "gemini":
            result.model_served = _get(response, "model_version")
            usage = _get(response, "usage_metadata")
            result.usage = {
                "input_tokens": _get(usage, "prompt_token_count", 0) or 0,
                "output_tokens": _get(usage, "candidates_token_count", 0) or 0,
                "thoughts_tokens": _get(usage, "thoughts_token_count", 0) or 0,
                "cache_read_input_tokens": _get(usage, "cached_content_token_count", 0) or 0,
            }
            candidates = _get(response, "candidates") or []
            blocked = _name(_get(_get(response, "prompt_feedback"), "block_reason"))
            result.stop_reason = _name(_get(candidates[0], "finish_reason")) if candidates else None
            if blocked or not candidates:
                result.refusal_category = blocked or "NO_CANDIDATES"
                return result
            if result.stop_reason in {"SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "RECITATION"}:
                result.refusal_category = result.stop_reason
                return result
            text = None if result.stop_reason == "MAX_TOKENS" else response.text
        else:
            result.stop_reason = _get(response, "stop_reason")
            result.model_served = _get(response, "model")
            result.usage = _dump(_get(response, "usage"))
            result.usage.setdefault("cache_read_input_tokens", 0)
            result.fell_back = any(
                _get(entry, "type") == "fallback_message"
                for entry in result.usage.get("iterations", []) or []
            )
            if result.fell_back:
                log_fallback(logger, "label model", f"{model} -> {result.model_served}")
            if result.stop_reason == "refusal":
                result.refusal_category = _get(_get(response, "stop_details"), "category") or "refusal"
                return result
            text = None if result.stop_reason == "max_tokens" else next(
                (_get(block, "text") for block in _get(response, "content", [])
                 if _get(block, "type") == "text"), None,
            )
        result.parsed = _parse(text, schema)
    except (ValueError, TypeError, AttributeError, StopIteration):
        result.error = "unparseable output"
    return result


async def acall_structured(
    client, *, provider: str, model: str, system: str, user: str, schema: dict,
    effort: str = "medium", max_tokens: int = 16000, thinking_level: str = "low",
) -> CallResult:
    """Capture provider errors per call; only transient Gemini errors are retried."""
    if provider not in PROVIDERS:
        raise ValueError(f"Unknown label provider: {provider}")
    result = CallResult()
    for attempt in range(5 if provider == "gemini" else 1):
        result.api_calls += 1
        try:
            create, kwargs = _request(
                client, provider=provider, model=model, system=system, user=user,
                schema=schema, effort=effort, max_tokens=max_tokens,
                thinking_level=thinking_level, asynchronous=True,
            )
            response = create(**kwargs)
            if inspect.isawaitable(response):
                response = await response
            break
        except Exception as exc:  # noqa: BLE001 -- SDK failures must not kill the batch.
            delay = _backoff_delay(exc, provider, attempt)
            if delay is None:
                return _api_error(result, exc)
            await asyncio.sleep(delay)
    return _map_response(result, response, provider=provider, model=model, schema=schema)


def call_structured(
    client, *, provider: str, model: str, system: str, user: str, schema: dict,
    effort: str = "medium", max_tokens: int = 16000, thinking_level: str = "low",
) -> CallResult:
    """Use a sync SDK client, without creating or borrowing any event loop.

    In an event loop prefer acall_structured to avoid blocking.
    """
    if provider not in PROVIDERS:
        raise ValueError(f"Unknown label provider: {provider}")
    result = CallResult()
    for attempt in range(5 if provider == "gemini" else 1):
        result.api_calls += 1
        try:
            create, kwargs = _request(
                client, provider=provider, model=model, system=system, user=user,
                schema=schema, effort=effort, max_tokens=max_tokens,
                thinking_level=thinking_level, asynchronous=False,
            )
            response = create(**kwargs)
            break
        except Exception as exc:  # noqa: BLE001 -- SDK failures are recorded per call.
            delay = _backoff_delay(exc, provider, attempt)
            if delay is None:
                return _api_error(result, exc)
            time.sleep(delay)
    return _map_response(result, response, provider=provider, model=model, schema=schema)
