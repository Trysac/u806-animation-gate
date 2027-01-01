"""Run the gate over a unit list; write the C5 report and the contact sheets."""

from __future__ import annotations

import html
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from ._version import __version__
from .core.rules import ACTIONS, Finding, analyze_clip, finding
from .errors import AnimGateError
from .events import Event, load_events
from .loader import DEFAULTS, Reader, load_limits, load_sample, load_units
from .schema import load_schema, validate


def _exception(
    subject: str, action: str, samples: dict[str, dict[str, Any] | None], cfg: dict[str, Any]
) -> list[Finding]:
    for sample in samples.values():
        if sample is None:
            continue
        if any(cfg["action_names"].get(name) == action for name in sample["clips"]):
            msg = "an exception is listed but the file already holds a clip for this action"
            return [finding("exception-for-existing", "error", subject, None, None, msg)]
    return []


def _position(event: Event, clip: dict[str, Any]) -> float:
    frames = len(clip["frames"])
    return event.time * (frames - 1) if event.normalized else event.time * clip["fps"]


def _event_findings(
    subject: str,
    name: str,
    clip: dict[str, Any],
    events: dict[str, list[Event]],
    hit_names: list[str],
) -> tuple[list[Finding], int | None]:
    hits = [e for e in events.get(name, []) if e.name.lower() in hit_names]
    if not hits:
        return [finding("missing-event", "error", subject, None, None, "no hit event")], None
    last = len(clip["frames"]) - 1
    out: list[Finding] = []
    index: int | None = None
    for event in hits:
        pos = _position(event, clip)
        if pos < 0 or pos > last + 1e-9:
            limit = 1.0 if event.normalized else round(last / clip["fps"], 4)
            msg = f"hit event {event.name} lies outside the clip"
            out.append(finding("event-outside-clip", "error", subject, event.time, limit, msg))
        elif index is None:
            index = round(pos)
    return out, index


def _sheet(
    out_dir: Path, uid: str, action: str, frames: int, hit: int | None, source: tuple[str, str]
) -> list[dict[str, Any]]:
    """Write one contact sheet and return the frames that Blender must render for it."""
    middle = frames // 2
    shots = [
        ("first", 0, ""),
        ("hit", hit if hit is not None else middle, "" if hit is not None else " (no hit event)"),
        ("middle", middle, ""),
        ("last", frames - 1, ""),
    ]
    lines = [
        "<!doctype html>",
        '<html lang="en"><head><meta charset="utf-8">',
        f"<title>{html.escape(uid)} / {html.escape(action)}</title></head><body>",
        f"<h1>{html.escape(uid)} / {html.escape(action)}</h1>",
    ]
    wanted: list[dict[str, Any]] = []
    for label, index, note in shots:
        path = f"frames/{uid}/{action}/{label}.png"
        wanted.append({"file": source[0], "clip": source[1], "frame": index, "path": path})
        src = f"../{html.escape(path)}"
        caption = f"{label}: frame {index}{note}"
        lines.append(
            f'<figure><img src="{src}" alt="{label}"><figcaption>{caption}</figcaption></figure>'
        )
    lines.append("</body></html>")
    target = out_dir / "contact" / f"{uid}--{action}.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    return wanted


def _check_unit(
    unit: dict[str, Any], base: Path, reader: Reader, cfg: dict[str, Any], out_dir: Path
) -> tuple[list[Finding], int, list[dict[str, Any]]]:
    uid = unit["id"]
    actions = unit["actions"]
    out: list[Finding] = []
    measured = 0
    shots: list[dict[str, Any]] = []
    files = sorted({spec["file"] for spec in actions.values() if "file" in spec})
    samples: dict[str, dict[str, Any] | None] = {}
    static: set[str] = set()
    for name in files:
        data = reader.read(base / (name + ".sample.json"))
        if data is None:
            msg = f"no sampler output for {name}; run the Blender sampler first"
            out.append(finding("not-measured", "info", uid, None, None, msg))
            samples[name] = None
            continue
        sample = load_sample(data)
        samples[name] = sample
        if sample["has_mesh"] and not sample["clips"]:
            static.add(name)
            msg = f"{name} has a mesh but no animation"
            out.append(finding("static-model-substitute", "error", uid, None, None, msg))
    cache: dict[str, dict[str, list[Event]]] = {}
    for action in ACTIONS:
        spec = actions[action]
        subject = f"{uid}/{action}"
        if "exception" in spec:
            out += _exception(subject, action, samples, cfg)
            continue
        name = spec["file"]
        maybe = samples[name]
        if maybe is None or name in static:
            continue
        sample = maybe
        clip = sample["clips"].get(spec["clip"])
        if clip is None:
            msg = f"clip {spec['clip']} is not in {name}"
            out.append(finding("missing-action", "error", subject, None, None, msg))
            continue
        clip_cfg = cfg["clips"].get(name, {}).get(spec["clip"], {})
        if clip_cfg.get("declared-code"):
            msg = "clip is declared as code-driven and is not measured"
            out.append(finding("declared-code", "info", subject, None, None, msg))
            continue
        lim = dict(cfg["defaults"])
        lim.update({k: v for k, v in clip_cfg.items() if k in DEFAULTS})
        out += analyze_clip(
            subject,
            clip,
            sample,
            lim,
            loop=bool(clip_cfg.get("loop", False)),
            in_place=bool(clip_cfg.get("in_place", False)),
            base_speed=clip_cfg.get("base_speed_ms"),
        )
        measured += 1
        hit: int | None = None
        if name not in cache:
            cache[name] = load_events(base / name, reader.read)
        if action == "attack":
            found, hit = _event_findings(
                subject, spec["clip"], clip, cache[name], cfg["hit_event_names"]
            )
            out += found
        shots += _sheet(out_dir, uid, action, len(clip["frames"]), hit, (name, spec["clip"]))
    return out, measured, shots


def run_check(units_path: Path, limits_path: Path, out_dir: Path, now: datetime) -> dict[str, Any]:
    """Check every unit, write ``report.json``, ``shots.json`` and the contact sheets.

    Paths inside the unit list are relative to the folder of ``units_path``. ``now`` is injected
    so that two runs differ only in ``date``.
    """
    base = units_path.parent
    reader = Reader(base)
    units = load_units(reader, units_path)
    cfg, cfg_sha = load_limits(reader, limits_path)
    findings: list[Finding] = []
    measured = 0
    shots: list[dict[str, Any]] = []
    for unit in sorted(units["units"], key=lambda u: u["id"]):
        found, count, wanted = _check_unit(unit, base, reader, cfg, out_dir)
        findings += found
        measured += count
        shots += wanted
    findings.sort(key=lambda f: (f["subject"], f["rule"], f["message"]))
    errors = sum(1 for f in findings if f["severity"] == "error")
    warnings = sum(1 for f in findings if f["severity"] == "warning")
    unmeasured = sum(1 for f in findings if f["rule"] == "not-measured")
    if errors:
        verdict = "fail"
    elif unmeasured:
        verdict = "not_measured"
    else:
        verdict = "pass"
    summary = (
        f"{len(units['units'])} units, {measured} clips measured: {errors} errors, "
        f"{warnings} warnings, {unmeasured} not measured"
    )
    report: dict[str, Any] = {
        "tool": "anim-gate",
        "tool_version": __version__,
        "date": now.isoformat(),
        "inputs": reader.inputs(),
        "config_sha256": cfg_sha,
        "verdict": verdict,
        "findings": findings,
        "summary": summary,
    }
    if validate(report, load_schema("c5-tool-report.v1")):
        raise AnimGateError("internal", "the report does not match tool-report.v1")
    out_dir.mkdir(parents=True, exist_ok=True)
    text = json.dumps(report, sort_keys=True, indent=2) + "\n"
    (out_dir / "report.json").write_bytes(text.encode("utf-8"))
    plan = json.dumps({"shots": shots}, sort_keys=True, indent=2) + "\n"
    (out_dir / "shots.json").write_bytes(plan.encode("utf-8"))
    return report
