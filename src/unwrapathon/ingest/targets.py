"""Shared dataset naming and source-ID rules (no filesystem writes)."""

import re

PROTECTED = {
    "spotify_90d", "spotify_6w", "gplay_apps", "steam_games",
    "steam_1145360", "steam_2246340", "gplay_com_google_android_youtube",
}
SLUG = re.compile(r"[a-z0-9_]{1,64}\Z")
STEAM_ID = re.compile(r"[1-9][0-9]*\Z")
GPLAY_PACKAGE = re.compile(r"[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+\Z")


def dataset_name(source: str, apps: list[str]) -> str:
    prefix = "steam" if source == "steam" else "gplay"
    first = re.sub(r"[.-]", "_", apps[0].lower())
    suffix = f"_plus{len(apps) - 1}" if len(apps) > 1 else ""
    return f"{prefix}_{first}{suffix}"


def valid_steam_id(value: str) -> bool:
    return STEAM_ID.fullmatch(value) is not None


def valid_gplay_package(value: str) -> bool:
    return len(value) <= 150 and GPLAY_PACKAGE.fullmatch(value) is not None
