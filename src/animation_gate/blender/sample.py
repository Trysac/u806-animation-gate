"""Blender sampler: writes per-frame joint positions and rotations as JSON.

Run: ``blender -b model.fbx --python sample.py -- out.sample.json foot_l,foot_r``.
Joint positions are in armature space (z up); rotations are ``(w, x, y, z)`` quaternions.
"""

from __future__ import annotations

import importlib
import json
import sys
from typing import Any


def _sample(bpy: Any, feet: list[str]) -> dict[str, Any]:  # pragma: no cover
    objects = list(bpy.data.objects)
    has_mesh = any(o.type == "MESH" for o in objects)
    arm = next((o for o in objects if o.type == "ARMATURE"), None)
    if arm is None:
        return {"has_mesh": has_mesh, "rest": {}, "bones": [], "feet": [], "clips": {}}
    scene = bpy.context.scene
    fps = float(scene.render.fps) / float(scene.render.fps_base)
    rest = {b.name: list(b.matrix_local.to_quaternion()) for b in arm.data.bones}
    bones = [[b.parent.name, b.name] for b in arm.data.bones if b.parent]
    clips: dict[str, Any] = {}
    arm.animation_data_create()
    for action in bpy.data.actions:
        arm.animation_data.action = action
        start, end = (round(v) for v in action.frame_range)
        frames = []
        for number in range(start, end + 1):
            scene.frame_set(number)
            joints = {
                pb.name: {"p": list(pb.head), "q": list(pb.matrix.to_quaternion())}
                for pb in arm.pose.bones
            }
            frames.append({"joints": joints})
        ends = [
            int(fc.keyframe_points[-1].co.x) - start for fc in action.fcurves if fc.keyframe_points
        ]
        clips[action.name] = {"fps": fps, "frames": frames, "curve_end_frames": ends}
    return {
        "has_mesh": has_mesh,
        "rest": rest,
        "bones": bones,
        "feet": [f for f in feet if f in rest],
        "clips": clips,
    }


def main() -> None:  # pragma: no cover
    """Entry point inside Blender; arguments follow ``--``."""
    bpy = importlib.import_module("bpy")
    args = sys.argv[sys.argv.index("--") + 1 :]
    feet = args[1].split(",") if len(args) > 1 else []
    with open(args[0], "w", encoding="utf-8") as handle:
        json.dump(_sample(bpy, feet), handle)


if __name__ == "__main__":  # pragma: no cover
    main()
