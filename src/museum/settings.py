"""The settings of a gallery: ``museum.toml`` and an optional ``style.css`` beside it.

``MUSEUM_SETTINGS`` names the file. Without it, the first of these counts:
``museum.toml`` on the data volume, in the image, in the current folder.
Without a file, every setting has its default. An unknown key is an error, so
that a misspelled ``gps`` is not read as a default.

The password of the editor is a secret, so it is not here: see ``museum.web``.
"""

from __future__ import annotations

import os
import time
import tomllib
from dataclasses import dataclass, fields
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from .paths import APP, DATA


@dataclass(frozen=True)
class Settings:
    name: str = "museum"
    # The public address. Feeds, the sitemap and the editor link to it.
    address: str = "http://localhost:8080/"
    description: str = "Albums and pieces."
    language: str = "en"
    # For dates without a zone. Empty: the zone of the machine, UTC in the image.
    timezone: str = ""
    footer_name: str = ""
    footer_link: str = ""
    # Publish the position of photos and videos, and the nearest town.
    gps: bool = False
    # The address of a polyphony site. Empty: no mixtapes.
    mixtapes: str = ""
    # The editor accepts this user from a login proxy, not a password.
    proxy_user: str = ""
    proxy_header: str = "X-authentik-username"
    # The text of style.css, after the styles of museum.
    style: str = ""


def settings_file() -> Path | None:
    if path := os.environ.get("MUSEUM_SETTINGS"):
        return Path(path)
    for folder in (DATA, APP, Path()):
        if (folder / "museum.toml").is_file():
            return folder / "museum.toml"
    return None


def load(path: Path | None) -> Settings:
    if path is None:
        return Settings()
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    for field in fields(Settings):
        if field.name in data and type(data[field.name]) is not type(field.default):
            raise ValueError(
                f"{path}: {field.name} must be a {type(field.default).__name__}"
            )
    known = {field.name for field in fields(Settings)} - {"style"}
    if unknown := set(data) - known:
        raise ValueError(f"{path}: unknown settings: {', '.join(sorted(unknown))}")
    for key in ("address", "mixtapes"):
        if key in data and (data[key] or key == "address"):
            parts = urlsplit(data[key])
            if parts.scheme not in {"http", "https"} or not parts.hostname:
                raise ValueError(f"{path}: {key} must be an http or https address")
            data[key] = data[key].rstrip("/") + "/"
            if key == "address" and urlsplit(data[key]).path != "/":
                raise ValueError(f"{path}: the gallery needs a host of its own")
    if data.get("timezone"):
        ZoneInfo(data["timezone"])  # Raises for an unknown zone.
    style = path.with_name("style.css")
    if style.is_file():
        data["style"] = style.read_text(encoding="utf-8")
    return Settings(**data)


SETTINGS = load(settings_file())
if SETTINGS.timezone:
    # Python, exiftool and Hugo read this zone.
    os.environ["TZ"] = SETTINGS.timezone
    time.tzset()


def hugo_config() -> str:
    """The part of the Hugo configuration that comes from the settings."""
    from .rules import toml_string as quoted

    s = SETTINGS
    zone = f"timeZone = {quoted(s.timezone)}\n" if s.timezone else ""
    return f"""\
baseURL = {quoted(s.address)}
title = {quoted(s.name)}
locale = {quoted(s.language)}
{zone}
[params]
description = {quoted(s.description)}
footer_name = {quoted(s.footer_name)}
footer_link = {quoted(s.footer_link)}
gps = {str(s.gps).lower()}
mixtapes = {str(bool(s.mixtapes)).lower()}
style = {quoted(s.style)}
"""
