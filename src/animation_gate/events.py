"""Hit events: read only from the Unity .meta or a side file, never from the FBX."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from .errors import AnimGateError


@dataclass(frozen=True)
class Event:
    """One clip event; ``normalized`` means ``time`` is a 0..1 fraction of the clip."""

    name: str
    time: float
    normalized: bool


_NAME = re.compile(r"^(\s*(?:-\s*)?)name:\s*(.+?)\s*$")
_TIME = re.compile(r"^\s*-\s*time:\s*(\S+)")
_FUNC = re.compile(r"^\s*functionName:\s*(.*?)\s*$")


def parse_meta(text: str) -> dict[str, list[Event]]:
    """Parse the clip events of a Unity ``.meta`` file (times are normalized).

    Only the ``name`` key of a clip names it: curves and other nested lists also hold names, so the
    column of the key decides.
    """
    out: dict[str, list[Event]] = {}
    section: int | None = None
    column = 0
    clip: str | None = None
    pending: float | None = None
    for line in text.splitlines():
        indent = len(line) - len(line.lstrip())
        if line.strip() == "clipAnimations:":
            section, column = indent, 0
            continue
        if section is None or not line.strip():
            continue
        is_item = line.lstrip().startswith("- ")
        if indent < section or (indent == section and not is_item):
            section, clip = None, None
            continue
        if not column:
            column = indent + 2
        if is_item and indent + 2 == column:
            clip, pending = None, None
        name = _NAME.match(line)
        if name:
            if len(name.group(1)) != column:
                continue
            clip = name.group(2).strip("'\"")
            out.setdefault(clip, [])
            pending = None
            continue
        time = _TIME.match(line)
        if time:
            try:
                pending = float(time.group(1))
            except ValueError:
                pending = None
            continue
        func = _FUNC.match(line)
        if func and clip is not None and pending is not None:
            out[clip].append(Event(func.group(1).strip("'\""), pending, True))
            pending = None
    return out


def parse_side(text: str) -> dict[str, list[Event]]:
    """Parse a ``<file>.events.json`` side file: ``{clip: [{name, time_s}]}``."""
    try:
        raw = json.loads(text)
    except (ValueError, RecursionError) as exc:
        raise AnimGateError("bad-events", "events file is not valid JSON") from exc
    if not isinstance(raw, dict):
        raise AnimGateError("bad-events", "events file must be an object")
    out: dict[str, list[Event]] = {}
    for clip, items in raw.items():
        if not isinstance(items, list):
            raise AnimGateError("bad-events", "each clip needs a list of events")
        out[clip] = []
        for item in items:
            ok = isinstance(item, dict) and isinstance(item.get("name"), str)
            ok = ok and isinstance(item.get("time_s"), int | float)
            ok = ok and not isinstance(item.get("time_s"), bool)
            if not ok:
                raise AnimGateError("bad-events", "an event needs name and time_s")
            out[clip].append(Event(item["name"], float(item["time_s"]), False))
    return out


def load_events(model: Path, read: Callable[[Path], bytes | None]) -> dict[str, list[Event]]:
    """Load events for a model file from its side file and its ``.meta`` (never the model)."""
    out: dict[str, list[Event]] = {}
    sources = (
        (model.with_name(model.name + ".events.json"), parse_side),
        (model.with_name(model.name + ".meta"), parse_meta),
    )
    for path, parser in sources:
        data = read(path)
        if data is None:
            continue
        for clip, events in parser(data.decode("utf-8", errors="replace")).items():
            out.setdefault(clip, []).extend(events)
    return out
