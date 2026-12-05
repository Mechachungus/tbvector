import bpy
import os

import sys
_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
import config

BASE = config.PROJECT_ROOT

# 1. Check TBVector front-facing materials (world Y < -0.0)
bpy.ops.wm.read_factory_settings(use_empty=True)
with bpy.data.libraries.load(os.path.join(BASE, "TBVector - Exploded View", "TBVector.blend"), link=False) as (df, dt):
    dt.objects = list(df.objects)
for o in dt.objects:
    bpy.context.scene.collection.objects.link(o)

tb = bpy.data.objects["TBVector V2.2 with Suction Cup"]
bpy.context.view_layer.update()

mat_stats = {}
for p in tb.data.polygons:
    wc = tb.matrix_world @ p.center
    wn = (tb.matrix_world.to_3x3() @ p.normal).normalized()
    if wc.y < 10.0 and wn.y < -0.3:
        m = tb.material_slots[p.material_index].material
        mname = m.name if m else "None"
        mat_stats.setdefault(mname, []).append((wc.x, wc.y, wc.z))

print("=== Front-facing materials on TBVector (wc.y < 10, normal.y < -0.3) ===")
for mname, pts in sorted(mat_stats.items(), key=lambda kv: -len(kv[1])):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    zs = [p[2] for p in pts]
    mat = bpy.data.materials.get(mname)
    bsdf = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if mat and mat.node_tree else None
    bc = tuple(round(x, 3) for x in bsdf.inputs["Base Color"].default_value[:3]) if bsdf else None
    print(f"  {mname:22s}: polys={len(pts):4d} X=[{min(xs):.1f},{max(xs):.1f}] Y=[{min(ys):.1f},{max(ys):.1f}] Z=[{min(zs):.1f},{max(zs):.1f}] color={bc}")

# 2. Check Batuk mesh floor Z min across frames 1..110
bpy.ops.wm.read_factory_settings(use_empty=True)
with bpy.data.libraries.load(os.path.join(BASE, "lowpoly_dude_batuk.blend"), link=False) as (df, dt):
    dt.objects = ["CoughRig", "dude.002"]
    dt.actions = ["Batuk"]
for o in dt.objects:
    bpy.context.scene.collection.objects.link(o)

dude = bpy.data.objects["dude.002"]
crig = bpy.data.objects["CoughRig"]
scene = bpy.context.scene
for f in [1, 30, 60, 110]:
    scene.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    ev = dude.evaluated_get(dg)
    me = ev.to_mesh()
    zs = [(dude.matrix_world @ v.co).z for v in me.vertices]
    print(f"Batuk frame {f:3d}: minZ={min(zs):.4f}, maxZ={max(zs):.4f}")
    ev.to_mesh_clear()
