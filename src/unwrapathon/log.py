"""Stage logging and visible fallback collection."""

import logging
import os

FALLBACKS: list[str] = []
PACKAGE_LOGGER = "unwrapathon"


def _package_logger() -> logging.Logger:
    # One handler on the package logger only, so parent + child loggers never print twice.
    logger = logging.getLogger(PACKAGE_LOGGER)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
        logger.addHandler(handler)
    return logger


def get_logger(name: str) -> logging.Logger:
    package = _package_logger()
    if name != PACKAGE_LOGGER and not name.startswith(PACKAGE_LOGGER + "."):
        name = f"{PACKAGE_LOGGER}.{name}"
    logger = logging.getLogger(name)
    requested = os.environ.get("UNWRAPATHON_LOG_LEVEL", "INFO").upper()
    level = logging.getLevelNamesMapping().get(requested)
    if level is None:
        level = logging.INFO
        package.warning("invalid UNWRAPATHON_LOG_LEVEL %r; using INFO", requested)
    logger.setLevel(level)
    return logger


def log_fallback(logger: logging.Logger, what: str, detail: str) -> None:
    message = f"FALLBACK: {what}: {detail}"
    logger.warning(message)
    FALLBACKS.append(message)


def drain_fallbacks() -> list[str]:
    messages = FALLBACKS.copy()
    FALLBACKS.clear()
    return messages
