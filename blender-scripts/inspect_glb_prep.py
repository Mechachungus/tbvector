import bpy
import os

import sys
_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
import config

BASE = config.PROJECT_ROOT
SLICING_BLEND = os.path.join(BASE, "TBVector - Exploded View", "TBVector - 3D Slicing.blend")

OBJECTS = [
    "05 | Lengan dan dudukan suction cup",
    "06 | Penutup atas",
    "Papan Raspberry Pi",
    "07 | Modul depan",
    "Rangkaian elektronik bawah",
    "Bodi utama",
    "08 | Pelat bawah",
    "05 | Sisi yang ditampilkan",
    "05 | Sisi lepas",
    "06 | Sisi yang ditampilkan",
    "06 | Sisi lepas",
    "07 | Sisi yang ditampilkan",
    "07 | Sisi lepas",
    "08 | Sisi yang ditampilkan",
    "08 | Sisi lepas",
]

bpy.ops.wm.read_factory_settings(use_empty=True)
with bpy.data.libraries.load(SLICING_BLEND, link=False) as (df, dt):
    dt.objects = [o for o in OBJECTS if o in df.objects]
for o in dt.objects:
    bpy.context.scene.collection.objects.link(o)

used_mats = {}
total_polys = 0
for name in OBJECTS:
    obj = bpy.data.objects[name]
    polys = len(obj.data.polygons)
    total_polys += polys
    mat_counts = {}
    for p in obj.data.polygons:
        m = obj.material_slots[p.material_index].material if p.material_index < len(obj.material_slots) else None
        mname = m.name if m else "None"
        mat_counts[mname] = mat_counts.get(mname, 0) + 1
        if mname not in used_mats and m is not None:
            bsdf = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if m.node_tree else None
            if bsdf:
                bc = tuple(round(x, 3) for x in bsdf.inputs["Base Color"].default_value[:3])
                met = round(bsdf.inputs["Metallic"].default_value, 2)
                rough = round(bsdf.inputs["Roughness"].default_value, 2)
                used_mats[mname] = (bc, met, rough)
            else:
                used_mats[mname] = None
    top5 = sorted(mat_counts.items(), key=lambda kv: -kv[1])[:5]
    print(f"{name:36s}: polys={polys:6d}, unique_mats={len(mat_counts):3d}, top5={top5}")

print(f"\nTotal polys across 15 objects: {total_polys}")
print(f"Total unique used materials: {len(used_mats)}")

# Group used_mats by quantized (BaseColor, Metallic) to see how cleanly they cluster
clusters = {}
for mname, props in used_mats.items():
    if props is None:
        key = ("None", 0, 0)
    else:
        bc, met, rough = props
        # Quantize RGB to ~0.08 buckets
        q = (round(bc[0] * 12) / 12, round(bc[1] * 12) / 12, round(bc[2] * 12) / 12, round(met * 2) / 2)
        key = q
    clusters.setdefault(key, []).append(mname)

print(f"Quantized color clusters (~1/12 step): {len(clusters)}")
for k, names in sorted(clusters.items(), key=lambda kv: -len(kv[1]))[:20]:
    print(f"  cluster {k}: {len(names)} mats -> {names[:6]}")
