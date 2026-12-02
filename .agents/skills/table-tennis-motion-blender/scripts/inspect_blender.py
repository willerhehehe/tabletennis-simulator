#!/usr/bin/env python3
"""Read Blender scene metadata and evaluated transforms without saving changes."""

import argparse
import json
import math
from pathlib import Path
import sys

import bpy


PROVENANCE_KEYS = (
    "Upstream commit", "Source joints", "Source meshes", "Source",
    "Validation", "Reference", "来源", "动作来源", "动作说明", "肌腱数据",
)


def comma_list(values):
    return [token.strip() for value in values for token in value.split(",") if token.strip()]


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", help="Exact scene name; defaults to the active scene")
    parser.add_argument("--frames", help="Comma-separated frame numbers, including decimals")
    parser.add_argument("--objects", action="append", default=[], help="Comma-separated exact object names")
    parser.add_argument("--bone", action="append", default=[], metavar="ARMATURE:BONE", help="Exact pose bone selector; repeat as needed")
    parser.add_argument("--output", type=Path, help="Write JSON to a new file; omit to print it")
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    result = parser.parse_args(argv)
    result.object_names = list(dict.fromkeys(comma_list(result.objects)))
    result.bone_names = []
    for selector in dict.fromkeys(result.bone):
        armature, separator, bone = selector.partition(":")
        if not separator or not armature or not bone:
            parser.error(f"--bone requires ARMATURE:BONE, got {selector!r}")
        result.bone_names.append((armature, bone))
    result.frame_numbers = []
    if result.frames is not None:
        try:
            result.frame_numbers = [float(value) for value in comma_list([result.frames])]
            if not result.frame_numbers or not all(math.isfinite(frame) for frame in result.frame_numbers):
                raise ValueError
        except ValueError:
            parser.error("--frames requires a comma-separated list of finite numbers")
    return result


def scene_metadata(scene):
    fps_base = scene.render.fps_base
    provenance = {}
    for key in PROVENANCE_KEYS:
        value = scene.get(key)
        if isinstance(value, (str, int, bool)) or (isinstance(value, float) and math.isfinite(value)):
            provenance[key] = value
    return {
        "name": scene.name,
        "frame_range": [scene.frame_start, scene.frame_end],
        "active_frame": scene.frame_current + scene.frame_subframe,
        "fps": scene.render.fps / fps_base if fps_base else None,
        "unit_system": scene.unit_settings.system,
        "unit_scale": scene.unit_settings.scale_length,
        "camera": scene.camera.name if scene.camera else None,
        "cameras": [
            {"name": obj.name, "type": obj.data.type}
            for obj in sorted(scene.objects, key=lambda obj: obj.name)
            if obj.type == "CAMERA"
        ],
        "markers": [
            {"name": marker.name, "frame": marker.frame, "camera": marker.camera.name if marker.camera else None}
            for marker in sorted(scene.timeline_markers, key=lambda marker: (marker.frame, marker.name))
        ],
        "provenance": provenance,
    }


def transform(matrix):
    location, rotation, scale = matrix.decompose()
    return {
        "matrix_world": [list(row) for row in matrix],
        "location_world": list(location),
        "rotation_quaternion_wxyz": list(rotation),
        "scale": list(scale),
    }


def discover_targets(scene, args):
    objects = []
    bones = []
    for name in args.object_names:
        obj = scene.objects.get(name)
        if obj is None:
            raise ValueError(f"Object {name!r} is not in scene {scene.name!r}")
        objects.append(obj)
    for name, bone in args.bone_names:
        armature = scene.objects.get(name)
        if armature is None or armature.type != "ARMATURE" or bone not in armature.pose.bones:
            raise ValueError(f"Pose bone {name!r}:{bone!r} is not in scene {scene.name!r}")
        bones.append((armature, bone))
    return objects, bones


def collect_samples(scene, frames, objects, bones):
    if not objects and not bones:
        return []
    previous_frame, subframe = scene.frame_current, scene.frame_subframe
    samples = []
    try:
        with bpy.context.temp_override(scene=scene, view_layer=scene.view_layers[0]):
            for number in frames:
                frame = math.floor(number)
                scene.frame_set(frame, subframe=number - frame)
                graph = bpy.context.evaluated_depsgraph_get()
                object_transforms = {
                    obj.name: transform(obj.evaluated_get(graph).matrix_world)
                    for obj in objects
                }
                bones_world = {}
                for armature, name in bones:
                    evaluated = armature.evaluated_get(graph)
                    bone = evaluated.pose.bones[name]
                    world = evaluated.matrix_world
                    bones_world.setdefault(armature.name, {})[name] = {
                        **transform(world @ bone.matrix),
                        "head_world": list(world @ bone.head),
                        "tail_world": list(world @ bone.tail),
                    }
                samples.append({"frame": number, "objects": object_transforms, "pose_bones": bones_world})
    finally:
        scene.frame_set(previous_frame, subframe=subframe)
    return samples


def main():
    args = arguments()
    active = bpy.context.scene
    scene = bpy.data.scenes.get(args.scene) if args.scene else active
    if scene is None:
        raise ValueError(f"Scene {args.scene!r} was not found")
    objects, bones = discover_targets(scene, args)
    frames = args.frame_numbers or [scene.frame_current + scene.frame_subframe]
    summary = {
        "blender_version": bpy.app.version_string,
        "blend_file": bpy.data.filepath,
        "active_scene": active.name,
        "sampled_scene": scene.name,
        "scenes": [scene_metadata(item) for item in sorted(bpy.data.scenes, key=lambda item: item.name)],
        "samples": collect_samples(scene, frames, objects, bones),
    }
    rendered = json.dumps(summary, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
    if args.output:
        with args.output.open("x", encoding="utf-8") as output:
            output.write(rendered)
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
