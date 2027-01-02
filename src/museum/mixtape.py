"""``museum mixtape LINK FOLDER``: write the manifest of a mixtape.

LINK is a short link from the polyphony site in museum.toml.

Run it again on the same folder to update the track list. The title, date,
description and tags you wrote stay as they are.
"""

from __future__ import annotations

import json
import re
import sys
import tomllib
from datetime import UTC, datetime
from http.client import HTTPException
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .rules import SLUG, current_kind, toml_string
from .settings import SETTINGS

USAGE = "usage: museum mixtape <polyphony-share-link> <folder>"


LINK_ID = re.compile(r"[A-Za-z0-9]{8,43}")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def polyphony(path: str, body: bytes | None = None) -> dict:
    if not SETTINGS.mixtapes:
        raise ValueError("set mixtapes in museum.toml")
    request = Request(SETTINGS.mixtapes + "api/links" + path, data=body)
    if body is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with build_opener(NoRedirect).open(request, timeout=15) as response:
            raw = response.read(512 * 1024 + 1)
        if len(raw) > 512 * 1024:
            raise ValueError("response exceeds 512 KiB")
        data = json.loads(raw)
    except (OSError, HTTPException, ValueError) as exc:
        raise ValueError(f"polyphony: {exc}") from None
    if not isinstance(data, dict):
        raise ValueError("invalid polyphony response")
    return data


def share_link(name: str, source: str | None, tracks: list[dict]) -> str:
    rows = [{"link" if k == "url" else k: v for k, v in t.items()} for t in tracks]
    data = {"name": name, "tracks": rows}
    if source:
        data["source"] = source
    body = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
    key = polyphony("", body).get("id")
    if not isinstance(key, str) or not LINK_ID.fullmatch(key):
        raise ValueError("invalid polyphony link ID")
    return SETTINGS.mixtapes + key


def read_link(link: str) -> dict:
    address = link.partition("?")[0]
    key = address.removeprefix(SETTINGS.mixtapes)
    if address == key or not LINK_ID.fullmatch(key):
        raise ValueError("use a short link from the polyphony site in museum.toml")
    data = polyphony("/" + key)
    if not isinstance(data.get("name"), str) or not isinstance(
        data.get("tracks"), list
    ):
        raise ValueError("invalid polyphony playlist")
    for track in data["tracks"]:
        if isinstance(track, dict) and "link" in track:
            track["url"] = track.pop("link")
    return data


TRACK_KEYS = ("title", "artist", "album", "isrc", "url")


def https_url(value: object) -> bool:
    if not isinstance(value, str):
        return False
    parts = urlsplit(value)
    return parts.scheme == "https" and bool(parts.hostname)


def checked_tracks(data: dict) -> list[dict]:
    source = data.get("source")
    if source is not None and not https_url(source):
        raise ValueError("source must be the https link of the mixtape")
    tracks = data.get("tracks")
    if not isinstance(tracks, list) or not tracks:
        raise ValueError("a mixtape needs tracks with title and artist")
    clean = []
    for number, track in enumerate(tracks, 1):
        if not isinstance(track, dict):
            raise ValueError(f"track {number} must be a table")
        unknown = set(track) - set(TRACK_KEYS)
        if unknown:
            raise ValueError(f"track {number}: unknown keys {', '.join(unknown)}")
        if not all(isinstance(v, str) for v in track.values()):
            raise ValueError(f"track {number}: use text for each field")
        row = {
            k: track[k].strip() for k in TRACK_KEYS if k in track and track[k].strip()
        }
        if not row.get("title") or not row.get("artist"):
            raise ValueError(f"track {number} needs title and artist")
        if "url" in row and not https_url(row["url"]):
            raise ValueError(f"track {number}: url must be an https link")
        clean.append(row)
    return clean


def track_lines(data: dict) -> list[str]:
    lines = []
    if data.get("source"):
        lines.append(f"source = {toml_string(data['source'])}")
    for track in checked_tracks(data):
        lines += ["", "[[tracks]]"]
        lines += [f"{k} = {toml_string(v)}" for k, v in track.items()]
    return lines


def render(data: dict, old: dict) -> str:
    date = old.get("date") or datetime.now(UTC).replace(microsecond=0)
    lines = [
        'kind = "mixtape"',
        f"title = {toml_string(old.get('title') or data.get('name') or 'Mixtape')}",
        f"date = {date.isoformat()}",
    ]
    if old.get("description"):
        lines.append(f"description = {toml_string(old['description'])}")
    if old.get("tags"):
        lines.append("tags = [" + ", ".join(toml_string(t) for t in old["tags"]) + "]")
    lines += track_lines(data)
    return "\n".join(lines) + "\n"


def main(args: list[str]) -> int:
    if len(args) != 2:
        print(USAGE, file=sys.stderr)
        return 2
    link, folder = args[0], Path(args[1])
    if not SLUG.fullmatch(folder.resolve().name):
        print("The folder name must be a lowercase slug.", file=sys.stderr)
        return 2
    path = folder / "manifest.toml"
    old = tomllib.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    if old and current_kind(old.get("kind")) != "mixtape":
        print(f"{path} is not a mixtape manifest.", file=sys.stderr)
        return 1
    try:
        data = read_link(link)
        text = render(data, old)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 1
    tomllib.loads(text)  # Never write a file the processor cannot read.
    folder.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    print(f"Wrote {path}: {len(data['tracks'])} tracks")
    return 0
