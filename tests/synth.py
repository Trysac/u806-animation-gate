"""Synthetic projects for tests: generated joint arrays, never hand-made assets."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

ACTIONS = ("idle", "move", "attack", "damage", "death")
JOINTS = ("root", "foot_l", "foot_r", "hand")
LIMITS = {
    "tpose_tolerance_deg": 5,
    "skate_m": 0.05,
    "skate_speed_ms": 0.2,
    "loop_pose_deg": 5,
    "loop_velocity_ms": 0.5,
    "bone_len_pct": 1,
    "sharp_turn_deg": 90,
    "penetration_m": 0.02,
}
DEFAULT_CFG = {"idle": {"loop": True}, "move": {"loop": True}}


def quat_z(deg: float) -> list[float]:
    half = math.radians(deg) / 2.0
    return [math.cos(half), 0.0, 0.0, math.sin(half)]


def make_clip(
    n: int = 5,
    fps: float = 30.0,
    angles: list[float] | None = None,
    foot_x: list[float] | None = None,
    hand_len: list[float] | None = None,
    ends: list[int] | None = None,
    foot_r_y: float = -0.1,
    foot_r_x: list[float] | None = None,
) -> dict[str, Any]:
    turns = angles or [20 * math.sin(2 * math.pi * k / (n - 1)) for k in range(n)]
    frames = []
    for k in range(n):
        fx = foot_x[k] if foot_x else 0.0
        rx = foot_r_x[k] if foot_r_x else 0.0
        hl = hand_len[k] if hand_len else 0.3
        joints = {
            "root": {"p": [0.0, 0.0, 1.0], "q": quat_z(turns[k])},
            "foot_l": {"p": [fx, 0.1, 0.0], "q": quat_z(0)},
            "foot_r": {"p": [rx, foot_r_y, 0.0], "q": quat_z(0)},
            "hand": {"p": [hl, 0.0, 1.0], "q": quat_z(0)},
        }
        frames.append({"joints": joints})
    return {"fps": fps, "frames": frames, "curve_end_frames": ends or []}


def good_clips() -> dict[str, Any]:
    return {action: make_clip() for action in ACTIONS}


def write_project(
    root: Path,
    *,
    clips: dict[str, Any] | None = None,
    actions: dict[str, Any] | None = None,
    clip_cfg: dict[str, Any] | None = None,
    events: dict[str, Any] | None = None,
    has_mesh: bool = True,
    defaults: dict[str, Any] | None = None,
    action_names: dict[str, str] | None = None,
    meta: str | None = None,
) -> tuple[Path, Path]:
    root.mkdir(parents=True, exist_ok=True)
    acts: dict[str, Any] = {a: {"file": "hero.fbx", "clip": a} for a in ACTIONS}
    acts.update(actions or {})
    units = {"units": [{"id": "hero", "actions": acts}]}
    names = {a: a for a in ACTIONS} if action_names is None else action_names
    cfg = {
        "defaults": LIMITS if defaults is None else defaults,
        "action_names": names,
        "clips": {"hero.fbx": DEFAULT_CFG if clip_cfg is None else clip_cfg},
    }
    sample = {
        "has_mesh": has_mesh,
        "rest": {j: [1.0, 0.0, 0.0, 0.0] for j in JOINTS},
        "bones": [["root", "foot_l"], ["root", "foot_r"], ["root", "hand"]],
        "feet": ["foot_l", "foot_r"],
        "parts": {j: 0.05 for j in JOINTS},
        "clips": good_clips() if clips is None else clips,
    }
    side = {"attack": [{"name": "hit", "time_s": 0.05}]} if events is None else events
    (root / "unidades.json").write_text(json.dumps(units))
    (root / "limites.json").write_text(json.dumps(cfg))
    (root / "hero.fbx").write_bytes(b"FBX hit 0.5")
    (root / "hero.fbx.sample.json").write_text(json.dumps(sample))
    (root / "hero.fbx.events.json").write_text(json.dumps(side))
    if meta is not None:
        (root / "hero.fbx.meta").write_text(meta)
    return root / "unidades.json", root / "limites.json"
