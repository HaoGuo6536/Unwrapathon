"""Provider-separated, content-addressed structured-response cache."""

import hashlib
import json
from dataclasses import asdict, fields

from unwrapathon.contracts import ThemeLabel
from unwrapathon.io import write_json_atomic
from unwrapathon.label.client import CallResult
from unwrapathon.log import get_logger
from unwrapathon.paths import cache_dir

logger = get_logger(__name__)


def cache_key(*, provider, model, system, schema, effort, user,
              max_tokens=16000, thinking_level="low") -> str:
    payload = {"provider": provider, "model": model, "system": system, "schema": schema,
               "effort": effort, "user": user, "max_tokens": max_tokens,
               "thinking_level": thinking_level}
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def read_cached(key: str) -> CallResult | None:
    path = cache_dir("labels") / f"{key}.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not {field.name for field in fields(CallResult)} <= data.keys():
            raise ValueError("cached result is missing required fields")
        if data["parsed"] is not None:
            data["parsed"] = ThemeLabel.model_validate(data["parsed"], strict=True)
        data["api_calls"] = 0
        return CallResult(**data)
    except FileNotFoundError:
        return None
    except (OSError, ValueError, TypeError, KeyError) as exc:
        logger.warning("Ignoring invalid label cache entry %s (%s)", key, type(exc).__name__)
        return None


def read_cached_request(kwargs: dict) -> CallResult | None:
    """Reuse complete legacy answers; never inherit an old exhausted-token failure.

    The new ceiling has its own request key. A complete answer to the identical
    prompt/schema/model under the old 16k ceiling remains usable and is reverified
    normally, including in offline replays. New responses are saved under the new key.
    """
    result = read_cached(cache_key(**kwargs))
    if result is None and kwargs.get("max_tokens", 16000) != 16000:
        legacy = read_cached(cache_key(**{**kwargs, "max_tokens": 16000}))
        if (legacy is not None and legacy.parsed is not None and legacy.error is None
                and legacy.refusal_category is None):
            result = legacy
    return result


def write_cached(key: str, result: CallResult) -> None:
    # Transient failures must not poison future online runs.
    if result.error and result.error != "unparseable output":
        return
    data = asdict(result)
    data["parsed"] = result.parsed.model_dump(mode="json") if result.parsed is not None else None
    write_json_atomic(cache_dir("labels") / f"{key}.json", data)
