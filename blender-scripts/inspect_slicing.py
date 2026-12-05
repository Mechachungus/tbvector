import bpy
import os
import json
from mathutils import Vector

import sys
_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
import config

BASE = config.PROJECT_ROOT
SLICING_BLEND = os.path.join(BASE, "TBVector - Exploded View", "TBVector - 3D Slicing.blend")
OUT_DIR = config.MASTER_OUTPUT_DIR


def get_world_bbox(obj):
    if not obj.bound_box:
        return None
    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    xs = [c.x for c in corners]
    ys = [c.y for c in corners]
    zs = [c.z for c in corners]
    return {
        "min": [round(min(xs), 3), round(min(ys), 3), round(min(zs), 3)],
        "max": [round(max(xs), 3), round(max(ys), 3), round(max(zs), 3)],
        "center": [round((min(xs)+max(xs))/2, 3), round((min(ys)+max(ys))/2, 3), round((min(zs)+max(zs))/2, 3)],
        "size": [round(max(xs)-min(xs), 3), round(max(ys)-min(ys), 3), round(max(zs)-min(zs), 3)],
    }


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(SLICING_BLEND, link=False) as (df, dt):
        dt.collections = list(df.collections)
        dt.objects = list(df.objects)

    scene = bpy.context.scene
    linked = set()
    for col in dt.collections:
        if col and col.name not in scene.collection.children:
            scene.collection.children.link(col)
            for o in col.all_objects:
                linked.add(o.name)
    for o in dt.objects:
        if o and o.name not in linked:
            scene.collection.objects.link(o)

    bpy.context.view_layer.update()

    print("=== Collections hierarchy ===")
    for col in bpy.data.collections:
        objs = [o.name for o in col.objects]
        print(f"  Col '{col.name}': objs={objs} children={[c.name for c in col.children]}")

    print("\n=== All 26 Objects in TBVector - 3D Slicing.blend ===")
    report = []
    for obj in sorted(bpy.data.objects, key=lambda x: x.name):
        used_mats = []
        if obj.type == 'MESH' and obj.data:
            used_idx = set(p.material_index for p in obj.data.polygons)
            used_mats = sorted(set(
                obj.material_slots[i].material.name if (i < len(obj.material_slots) and obj.material_slots[i].material) else "None"
                for i in used_idx
            ))
        bbox = get_world_bbox(obj)
        cols = [c.name for c in obj.users_collection]
        info = {
            "name": obj.name,
            "type": obj.type,
            "collections": cols,
            "parent": obj.parent.name if obj.parent else None,
            "loc": [round(v, 4) for v in obj.location],
            "rot": [round(v, 4) for v in obj.rotation_euler],
            "scale": [round(v, 4) for v in obj.scale],
            "bbox": bbox,
            "slot_count": len(obj.material_slots),
            "used_mats_count": len(used_mats),
            "used_mats": used_mats,
        }
        if obj.type == 'CAMERA' and obj.data:
            info["lens"] = round(obj.data.lens, 2)
            info["sensor_width"] = round(obj.data.sensor_width, 2)
            info["clip_start"] = obj.data.clip_start
            info["clip_end"] = obj.data.clip_end
        if obj.type == 'MESH' and obj.data:
            info["verts"] = len(obj.data.vertices)
            info["polys"] = len(obj.data.polygons)
        report.append(info)
        print(f"  {obj.name:34s} [{obj.type:6s}] cols={cols} loc={info['loc']} rot={info['rot']}")
        if bbox:
            print(f"     bbox min={bbox['min']} max={bbox['max']} size={bbox['size']} used_mats={len(used_mats)}/{len(obj.material_slots)}")
        if obj.type == 'MESH':
            print(f"     sample used_mats={used_mats[:12]} ... cut_mats={[m for m in used_mats if 'irisan' in m.lower() or '13,38,62' in m or '0,255,0' in m or '255,0,0' in m]}")
        if obj.type == 'CAMERA':
            print(f"     lens={info['lens']} sensor={info['sensor_width']}")

    out_path = os.path.join(OUT_DIR, "slicing_inspection.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(f"\nSaved {out_path}")


if __name__ == "__main__":
    main()
