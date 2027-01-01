"""Runs inside Blender: builds a small rigged model with two clips, as FBX and GLB."""

from __future__ import annotations

import importlib
import math
import sys


def main() -> None:
    bpy = importlib.import_module("bpy")
    out = sys.argv[sys.argv.index("--") + 1]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.object.armature_add()
    arm = bpy.context.object
    bpy.ops.object.mode_set(mode="EDIT")
    bones = arm.data.edit_bones
    hip = bones[0]
    hip.name = "hip"
    hip.head, hip.tail = (0, 0, 1), (0, 0, 1.5)
    foot = bones.new("foot_l")
    foot.head, foot.tail, foot.parent = (0.1, 0, 0.02), (0.1, 0.2, 0.02), hip
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.mesh.primitive_cube_add(size=0.5, location=(0, 0, 1.2))
    mesh = bpy.context.object
    mesh.parent = arm
    mesh.modifiers.new("rig", "ARMATURE").object = arm
    mesh.vertex_groups.new(name="hip").add(range(8), 1, "ADD")
    arm.animation_data_create()
    bone = arm.pose.bones["hip"]
    bone.rotation_mode = "QUATERNION"
    for name, swing in (("Idle", 0.3), ("Walk", 0.6)):
        action = bpy.data.actions.new(name)
        action.use_fake_user = True
        arm.animation_data.action = action
        for frame, angle in ((1, 0.0), (6, swing), (11, 0.0)):
            bone.rotation_quaternion = (math.cos(angle / 2), math.sin(angle / 2), 0, 0)
            bone.keyframe_insert("rotation_quaternion", frame=frame)
    bpy.ops.export_scene.fbx(
        filepath=out + ".fbx", bake_anim_use_all_actions=True, add_leaf_bones=False
    )
    bpy.ops.export_scene.gltf(filepath=out + ".glb", export_animation_mode="ACTIONS")
    bpy.data.objects.remove(mesh)
    bpy.ops.export_scene.gltf(filepath=out + "-bare.glb", export_animation_mode="ACTIONS")


if __name__ == "__main__":
    main()
