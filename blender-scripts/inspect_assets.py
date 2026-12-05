import bpy
import os
import json
from mathutils import Vector

import sys
_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
import config

BASE_DIR = config.PROJECT_ROOT
OUT_DIR = config.MASTER_OUTPUT_DIR

BLEND_FILES = [
    os.path.join(BASE_DIR, "lowpoly_dude.blend"),
    os.path.join(BASE_DIR, "lowpoly_dude_batuk.blend"),
    os.path.join(BASE_DIR, "TBVector - Exploded View", "TBVector.blend"),
    os.path.join(BASE_DIR, "TBVector - Exploded View", "TBVector - 3D Slicing.blend"),
]

FBX_FILE = os.path.join(BASE_DIR, "LowPoly_Walking.fbx")


def get_world_bbox_dims(obj):
    if obj.type != 'MESH' and not obj.bound_box:
        return None
    try:
        corners = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
        xs = [c.x for c in corners]
        ys = [c.y for c in corners]
        zs = [c.z for c in corners]
        return {
            "min": [round(min(xs), 4), round(min(ys), 4), round(min(zs), 4)],
            "max": [round(max(xs), 4), round(max(ys), 4), round(max(zs), 4)],
            "size": [round(max(xs) - min(xs), 4), round(max(ys) - min(ys), 4), round(max(zs) - min(zs), 4)],
        }
    except Exception:
        return None


def get_action_info(act):
    info = {
        "name": act.name,
        "frame_range": [round(act.frame_range[0], 2), round(act.frame_range[1], 2)],
    }
    # Handle Blender 5.x slotted actions and legacy fcurves
    fcurve_count = 0
    animated_bones = set()
    root_motion_info = {}
    fcurves = []
    if hasattr(act, "fcurves") and len(act.fcurves) > 0:
        fcurves = list(act.fcurves)
    elif hasattr(act, "layers"):
        for layer in act.layers:
            for strip in layer.strips:
                if hasattr(strip, "channelbags"):
                    for cb in strip.channelbags:
                        fcurves.extend(list(cb.fcurves))
                elif hasattr(strip, "channelbag"):
                    pass
    fcurve_count = len(fcurves)
    for fc in fcurves:
        dp = fc.data_path
        if 'pose.bones["' in dp:
            bname = dp.split('pose.bones["')[1].split('"]')[0]
            animated_bones.add(bname)
            if "location" in dp and bname.lower() in ("root", "hips", "mixamorig:hips", "pelvis", "torso"):
                vals = [kp.co[1] for kp in fc.keyframe_points]
                if vals:
                    root_motion_info[f"{bname}.location[{fc.array_index}]"] = [round(min(vals), 4), round(max(vals), 4)]
        elif dp == "location":
            vals = [kp.co[1] for kp in fc.keyframe_points]
            if vals:
                root_motion_info[f"object.location[{fc.array_index}]"] = [round(min(vals), 4), round(max(vals), 4)]

    info["fcurve_count"] = fcurve_count
    info["animated_bone_count"] = len(animated_bones)
    info["animated_bones_sample"] = sorted(list(animated_bones))[:30]
    info["root_motion_ranges"] = root_motion_info
    if hasattr(act, "slots"):
        slots_list = []
        for s in act.slots:
            sname = getattr(s, "name_display", getattr(s, "identifier", repr(s)))
            stype = getattr(s, "target_id_type", "?")
            slots_list.append(f"{sname} ({stype})")
        info["slots"] = slots_list
    return info


def collect_scene_report(label):
    report = {
        "file": label,
        "collections": [c.name for c in bpy.data.collections],
        "objects": [],
        "armatures": [],
        "actions": [],
        "materials": [m.name for m in bpy.data.materials],
    }
    bpy.context.view_layer.update()

    for obj in bpy.data.objects:
        obj_info = {
            "name": obj.name,
            "type": obj.type,
            "parent": obj.parent.name if obj.parent else None,
            "location": [round(v, 4) for v in obj.location],
            "rotation_euler": [round(v, 4) for v in obj.rotation_euler],
            "scale": [round(v, 4) for v in obj.scale],
            "dimensions": [round(v, 4) for v in obj.dimensions],
            "world_bbox": get_world_bbox_dims(obj),
            "modifiers": [f"{m.name}:{m.type}" for m in obj.modifiers],
            "materials": [ms.material.name if ms.material else None for ms in obj.material_slots],
        }
        if obj.type == 'MESH' and obj.data:
            obj_info["verts"] = len(obj.data.vertices)
            obj_info["edges"] = len(obj.data.edges)
            obj_info["polys"] = len(obj.data.polygons)
            obj_info["vertex_groups_count"] = len(obj.vertex_groups)
            obj_info["vertex_groups_sample"] = [vg.name for vg in obj.vertex_groups][:25]
        if obj.animation_data:
            obj_info["active_action"] = obj.animation_data.action.name if obj.animation_data.action else None
            obj_info["nla_tracks"] = [t.name for t in obj.animation_data.nla_tracks]
        report["objects"].append(obj_info)

    for arm in bpy.data.armatures:
        bones = [b.name for b in arm.bones]
        report["armatures"].append({
            "name": arm.name,
            "bone_count": len(bones),
            "bones": bones,
        })

    for act in bpy.data.actions:
        report["actions"].append(get_action_info(act))

    return report


def inspect_blend(filepath):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(filepath, link=False) as (data_from, data_to):
        lib_summary = {
            "collections": list(data_from.collections),
            "objects": list(data_from.objects),
            "armatures": list(data_from.armatures),
            "meshes": list(data_from.meshes),
            "actions": list(data_from.actions),
            "materials": list(data_from.materials),
        }
        data_to.objects = list(data_from.objects)
        data_to.actions = list(data_from.actions)
        data_to.collections = list(data_from.collections)

    # Link loaded objects into the active scene so world transforms & dimensions evaluate
    scene = bpy.context.scene
    linked_names = set()
    for col in data_to.collections:
        if col and col.name not in scene.collection.children:
            try:
                scene.collection.children.link(col)
                for o in col.all_objects:
                    linked_names.add(o.name)
            except Exception:
                pass
    for obj in data_to.objects:
        if obj and obj.name not in linked_names:
            try:
                scene.collection.objects.link(obj)
            except Exception:
                pass

    rep = collect_scene_report(os.path.relpath(filepath, BASE_DIR))
    rep["library_data_from"] = lib_summary
    return rep


def inspect_fbx(filepath):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=filepath)
    return collect_scene_report(os.path.relpath(filepath, BASE_DIR))


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    results = {
        "blender_version": bpy.app.version_string,
        "files": [],
    }
    for bf in BLEND_FILES:
        print(f"Inspecting BLEND: {bf}")
        results["files"].append(inspect_blend(bf))
    print(f"Inspecting FBX: {FBX_FILE}")
    results["files"].append(inspect_fbx(FBX_FILE))

    out_json = os.path.join(OUT_DIR, "inspection_report.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print(f"Saved inspection report to {out_json}")


if __name__ == "__main__":
    main()
