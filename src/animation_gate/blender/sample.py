"""Blender side of the gate: samples the clips of a model and renders contact-sheet frames.

Run it with a factory scene; ``--python-exit-code`` makes Blender report a failed script::

    blender -b --factory-startup --python-exit-code 1 --python sample.py -- \\
        sample hero.fbx hero.fbx.sample.json foot_l,foot_r
    blender -b --factory-startup --python-exit-code 1 --python sample.py -- \\
        render out/shots.json <units folder> out

Joint positions are in world space, in metres and z up, so the scale of an imported armature is
applied. Rotations are ``(w, x, y, z)`` quaternions.
"""

from __future__ import annotations

import importlib
import json
import math
import sys
from pathlib import Path
from typing import Any


def clip_name(action: str) -> str:
    """Drop the ``Armature|`` prefixes that FBX importers put before the clip name."""
    return action.rsplit("|", 1)[-1]


def _open(bpy: Any, model: Path) -> None:  # pragma: no cover
    bpy.ops.wm.read_factory_settings(use_empty=True)
    suffix = model.suffix.lower()
    if suffix == ".blend":
        bpy.ops.wm.open_mainfile(filepath=str(model))
    elif suffix in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(model))
    elif suffix == ".fbx":
        try:
            bpy.ops.wm.fbx_import(filepath=str(model))
        except AttributeError:  # Blender before 4.5 only has the add-on importer
            bpy.ops.import_scene.fbx(filepath=str(model))
    else:
        raise SystemExit(f"unsupported model format: {model.name}")


def _armature(bpy: Any) -> Any:  # pragma: no cover
    return next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)


def _meshes(bpy: Any) -> list[Any]:  # pragma: no cover
    """Meshes of the model, without the bone shape that the glTF importer adds to the file."""
    arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
    shapes = {b.custom_shape.name for arm in arms for b in arm.pose.bones if b.custom_shape}
    return [o for o in bpy.data.objects if o.type == "MESH" and o.name not in shapes]


def _fcurves(action: Any) -> list[Any]:  # pragma: no cover
    if hasattr(action, "fcurves"):  # removed in Blender 5
        return list(action.fcurves)
    bags = [b for layer in action.layers for strip in layer.strips for b in strip.channelbags]
    return [fc for bag in bags for fc in bag.fcurves]


def _clips(bpy: Any) -> dict[str, Any]:  # pragma: no cover
    """Map clip names to the actions that move bones; object-only actions are not clips."""
    out: dict[str, Any] = {}
    for action in bpy.data.actions:
        if any(fc.data_path.startswith("pose.bones") for fc in _fcurves(action)):
            short = clip_name(action.name)
            out[action.name if short in out else short] = action
    return out


def _play(arm: Any, action: Any) -> None:  # pragma: no cover
    """Assign the action on a clean pose, so no channel leaks from the previous clip."""
    data = arm.animation_data or arm.animation_data_create()
    data.action = None
    for track in data.nla_tracks:
        track.mute = True
    for bone in arm.pose.bones:
        bone.matrix_basis.identity()
    data.action = action
    if getattr(data, "action_slot", True) is None and data.action_suitable_slots:
        data.action_slot = data.action_suitable_slots[0]


def _sample(bpy: Any, feet: list[str]) -> dict[str, Any]:  # pragma: no cover
    has_mesh = bool(_meshes(bpy))
    arm = _armature(bpy)
    if arm is None:
        return {"has_mesh": has_mesh, "rest": {}, "bones": [], "feet": [], "clips": {}}
    scene = bpy.context.scene
    fps = float(scene.render.fps) / float(scene.render.fps_base)
    rest = {
        b.name: list((arm.matrix_world @ b.matrix_local).to_quaternion()) for b in arm.data.bones
    }
    missing = [f for f in feet if f not in rest]
    if missing:
        raise SystemExit(f"foot bones not in the armature: {', '.join(missing)}")
    clips: dict[str, Any] = {}
    for name, action in _clips(bpy).items():
        _play(arm, action)
        start, end = (round(v) for v in action.frame_range)
        frames = []
        for number in range(start, end + 1):
            scene.frame_set(number)
            joints = {}
            for bone in arm.pose.bones:
                world = arm.matrix_world @ bone.matrix
                joints[bone.name] = {
                    "p": list(world.to_translation()),
                    "q": list(world.to_quaternion()),
                }
            frames.append({"joints": joints})
        # A curve with one key is a constant, not a curve that stops early.
        ends = [
            round(fc.keyframe_points[-1].co.x) - start
            for fc in _fcurves(action)
            if len(fc.keyframe_points) > 1
        ]
        clips[name] = {"fps": fps, "frames": frames, "curve_end_frames": ends}
    return {
        "has_mesh": has_mesh,
        "rest": rest,
        "bones": [[b.parent.name, b.name] for b in arm.data.bones if b.parent],
        "feet": feet,
        "clips": clips,
    }


def _bounds(bpy: Any) -> tuple[Any, float]:  # pragma: no cover
    """Centre and radius of every evaluated mesh in the current frame."""
    vector = importlib.import_module("mathutils").Vector
    graph = bpy.context.evaluated_depsgraph_get()
    points = [
        obj.matrix_world @ vector(corner)
        for obj in (o.evaluated_get(graph) for o in _meshes(bpy))
        for corner in obj.bound_box
    ]
    if not points:
        raise SystemExit("the model has no mesh to render")
    low = vector([min(p[i] for p in points) for i in range(3)])
    high = vector([max(p[i] for p in points) for i in range(3)])
    return (low + high) / 2, max((high - low).length / 2, 0.01)


def _camera(bpy: Any) -> Any:  # pragma: no cover
    scene = bpy.context.scene
    camera = bpy.data.objects.new("gate_camera", bpy.data.cameras.new("gate_camera"))
    camera.data.type = "ORTHO"
    scene.collection.objects.link(camera)
    scene.camera = camera
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = scene.render.resolution_y = 384
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    return camera


def _render(  # pragma: no cover
    bpy: Any, shots: list[dict[str, Any]], base: Path, out: Path
) -> None:
    vector = importlib.import_module("mathutils").Vector
    view = vector((1.0, -2.0, 0.5)).normalized()
    for file in sorted({s["file"] for s in shots}):
        _open(bpy, base / file)
        arm, clips, camera = _armature(bpy), _clips(bpy), _camera(bpy)
        scene = bpy.context.scene
        for shot in (s for s in shots if s["file"] == file):
            action = clips[shot["clip"]]
            _play(arm, action)
            scene.frame_set(round(action.frame_range[0]) + shot["frame"])
            centre, radius = _bounds(bpy)
            camera.location = centre + view * (radius * 4)
            camera.rotation_euler = view.to_track_quat("Z", "Y").to_euler()
            camera.data.ortho_scale = radius * 2.2
            camera.data.clip_end = math.ceil(radius * 10)
            scene.render.filepath = str((out / shot["path"]).resolve())
            bpy.ops.render.render(write_still=True)


def main() -> None:  # pragma: no cover
    """Entry point inside Blender; arguments follow ``--``."""
    bpy = importlib.import_module("bpy")
    mode, *args = sys.argv[sys.argv.index("--") + 1 :]
    if mode == "sample":
        _open(bpy, Path(args[0]).resolve())
        feet = args[2].split(",") if len(args) > 2 else []
        Path(args[1]).write_text(json.dumps(_sample(bpy, feet)), encoding="utf-8")
    elif mode == "render":
        shots = json.loads(Path(args[0]).read_text(encoding="utf-8"))["shots"]
        _render(bpy, shots, Path(args[1]).resolve(), Path(args[2]).resolve())
    else:
        raise SystemExit(f"unknown mode: {mode}")


if __name__ == "__main__":  # pragma: no cover
    main()
