"""Bounded input loading and validation."""

from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
from typing import Any

from .core.rules import ACTIONS
from .errors import AnimGateError
from .schema import load_schema, validate

MAX_JSON_BYTES = 64 * 1024 * 1024
MAX_UNITS = 10_000
MAX_FRAMES = 100_000
MAX_JOINTS = 1024
MAX_PARTS = 64

# Starting values only: they are NOT validated against any production data; override them
# in limites.json.
DEFAULTS: dict[str, float] = {
    "tpose_tolerance_deg": 5.0,
    "skate_m": 0.05,
    "skate_speed_ms": 0.2,
    "loop_pose_deg": 5.0,
    "loop_velocity_ms": 0.5,
    "bone_len_pct": 1.0,
    "sharp_turn_deg": 90.0,
    "penetration_m": 0.02,
    "floor_height_m": 0.0,
}
CLIP_FLAGS = ("loop", "in_place", "declared-code")


class Reader:
    """Reads bounded files and records the SHA-256 of every input for the report."""

    def __init__(self, base: Path) -> None:
        self.base = base
        self.hashes: dict[str, str] = {}

    def read(self, path: Path) -> bytes | None:
        """Return the file bytes, or None when the file does not exist."""
        if not path.is_file():
            return None
        try:
            if path.stat().st_size > MAX_JSON_BYTES:
                raise AnimGateError("too-large", f"{path.name} exceeds the size limit")
            data = path.read_bytes()
        except OSError as exc:
            raise AnimGateError("unreadable", f"cannot read {path.name}") from exc
        rel = os.path.relpath(path, self.base).replace(os.sep, "/")
        self.hashes[rel] = hashlib.sha256(data).hexdigest()
        return data

    def require(self, path: Path) -> bytes:
        """Like ``read`` but a missing file is an error."""
        data = self.read(path)
        if data is None:
            raise AnimGateError("missing-input", f"cannot find {path.name}")
        return data

    def inputs(self) -> list[dict[str, str]]:
        """The sorted ``inputs`` list of the report."""
        return [{"path": p, "sha256": h} for p, h in sorted(self.hashes.items())]


def parse_json(data: bytes, what: str) -> Any:
    """Parse JSON, mapping every failure to a typed error."""
    try:
        return json.loads(data)
    except (ValueError, RecursionError) as exc:
        raise AnimGateError("bad-json", f"{what} is not valid JSON") from exc


def _is_num(value: Any) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool) and math.isfinite(value)


def load_units(reader: Reader, path: Path) -> dict[str, Any]:
    """Load and validate a C6 ``unit-list.v1`` file."""
    obj = parse_json(reader.require(path), "units file")
    errors = validate(obj, load_schema("c6-unit-list.v1"))
    if errors:
        raise AnimGateError("bad-units", errors[0])
    if len(obj["units"]) > MAX_UNITS:
        raise AnimGateError("bad-units", "too many units")
    seen: set[str] = set()
    for unit in obj["units"]:
        if unit["id"] in seen:
            raise AnimGateError("bad-units", "duplicate unit id")
        seen.add(unit["id"])
        for spec in unit["actions"].values():
            if "file" in spec:
                pure = PurePosixPath(spec["file"])
                if pure.is_absolute() or ".." in pure.parts or "\\" in spec["file"]:
                    raise AnimGateError(
                        "bad-units", "file must be a relative path inside the folder"
                    )
    return dict(obj)


def _limits_error(message: str) -> AnimGateError:
    return AnimGateError("bad-limits", message)


def _check_numbers(values: Any, allowed: set[str]) -> None:
    if not isinstance(values, dict):
        raise _limits_error("thresholds must be an object")
    for key, value in values.items():
        if key not in allowed or not _is_num(value) or value < 0:
            raise _limits_error(f"invalid threshold {key}")


def _check_clip_cfg(cfg: Any) -> None:
    if not isinstance(cfg, dict):
        raise _limits_error("a clip entry must be an object")
    for key, value in cfg.items():
        if key in CLIP_FLAGS:
            if not isinstance(value, bool):
                raise _limits_error(f"{key} must be true or false")
        else:
            _check_numbers({key: value}, {*DEFAULTS, "base_speed_ms"})


def load_limits(reader: Reader, path: Path) -> tuple[dict[str, Any], str]:
    """Load limites.json; returns the merged config and the SHA-256 of the file."""
    data = reader.require(path)
    raw = parse_json(data, "limits file")
    if not isinstance(raw, dict):
        raise _limits_error("limits file must be an object")
    cfg: dict[str, Any] = {
        "defaults": dict(DEFAULTS),
        "action_names": {},
        "hit_event_names": ["hit"],
        "clips": {},
    }
    defaults = raw.get("defaults", {})
    _check_numbers(defaults, set(DEFAULTS))
    cfg["defaults"].update(defaults)
    names = raw.get("action_names", {})
    if not isinstance(names, dict) or any(v not in ACTIONS for v in names.values()):
        raise _limits_error("action_names maps clip names to the five actions")
    cfg["action_names"] = names
    hits = raw.get("hit_event_names", ["hit"])
    if not isinstance(hits, list) or not hits or not all(isinstance(h, str) for h in hits):
        raise _limits_error("hit_event_names must be a non-empty list of names")
    cfg["hit_event_names"] = [h.lower() for h in hits]
    clips = raw.get("clips", {})
    if not isinstance(clips, dict):
        raise _limits_error("clips must be an object")
    for per_file in clips.values():
        if not isinstance(per_file, dict):
            raise _limits_error("clips entries are keyed by file and clip")
        for clip_cfg in per_file.values():
            _check_clip_cfg(clip_cfg)
    cfg["clips"] = clips
    return cfg, hashlib.sha256(data).hexdigest()


def _bad(message: str) -> AnimGateError:
    return AnimGateError("bad-sample", message)


def _vec(value: Any, size: int) -> list[float]:
    if not isinstance(value, list) or len(value) != size or not all(_is_num(x) for x in value):
        raise _bad(f"expected {size} finite numbers")
    return value


def _quat(value: Any) -> list[float]:
    quat = _vec(value, 4)
    if not any(quat):
        raise _bad("zero quaternion")
    return quat


def _names(value: Any, what: str) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
        raise _bad(f"{what} must be a list of names")
    return value


def _check_clip(clip: Any) -> set[str]:
    if not isinstance(clip, dict):
        raise _bad("a clip must be an object")
    fps = clip.get("fps")
    if fps is None or not _is_num(fps) or fps <= 0:
        raise _bad("fps must be positive")
    frames = clip.get("frames")
    if not isinstance(frames, list) or not 1 <= len(frames) <= MAX_FRAMES:
        raise _bad("a clip needs between 1 and the maximum number of frames")
    names: set[str] | None = None
    for frame in frames:
        joints = frame.get("joints") if isinstance(frame, dict) else None
        if not isinstance(joints, dict) or not 0 < len(joints) <= MAX_JOINTS:
            raise _bad("a frame needs a bounded joints object")
        if names is None:
            names = set(joints)
        elif set(joints) != names:
            raise _bad("every frame must hold the same joints")
        for joint in joints.values():
            if not isinstance(joint, dict):
                raise _bad("a joint must be an object")
            _vec(joint.get("p"), 3)
            _quat(joint.get("q"))
    ends = clip.setdefault("curve_end_frames", [])
    if not isinstance(ends, list) or not all(
        isinstance(x, int) and not isinstance(x, bool) for x in ends
    ):
        raise _bad("curve_end_frames must be a list of integers")
    return names or set()


def load_sample(data: bytes) -> dict[str, Any]:
    """Parse and validate the per-frame JSON written by the Blender sampler."""
    sample = parse_json(data, "sample")
    if (
        not isinstance(sample, dict)
        or not isinstance(sample.get("has_mesh"), bool)
        or not isinstance(sample.get("clips"), dict)
    ):
        raise _bad("sample needs has_mesh and clips")
    rest = sample.setdefault("rest", {})
    if not isinstance(rest, dict):
        raise _bad("rest must be an object")
    for quat in rest.values():
        _quat(quat)
    bones = sample.setdefault("bones", [])
    if not isinstance(bones, list):
        raise _bad("bones must be a list")
    for bone in bones:
        if len(_names(bone, "bone")) != 2:
            raise _bad("a bone needs two joints")
    feet = _names(sample.setdefault("feet", []), "feet")
    parts = sample.setdefault("parts", {})
    if (
        not isinstance(parts, dict)
        or len(parts) > MAX_PARTS
        or not all(_is_num(r) and r > 0 for r in parts.values())
    ):
        raise _bad("parts maps a bounded number of joints to positive radii")
    referenced = set(feet) | set(parts) | {j for bone in bones for j in bone}
    for clip in sample["clips"].values():
        if not referenced <= _check_clip(clip):
            raise _bad("a foot, bone or part joint is missing in a clip")
    return dict(sample)
