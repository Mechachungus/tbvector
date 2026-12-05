import bpy
import os
from mathutils import Vector

import sys
_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
import config

BASE = config.PROJECT_ROOT

# 1. Inspect CoughRig and Batuk
bpy.ops.wm.read_factory_settings(use_empty=True)
with bpy.data.libraries.load(os.path.join(BASE, "lowpoly_dude_batuk.blend"), link=False) as (df, dt):
    dt.objects = ["CoughRig", "dude.002"]
    dt.actions = ["Batuk"]
for o in dt.objects:
    bpy.context.scene.collection.objects.link(o)

crig = bpy.data.objects["CoughRig"]
dude = bpy.data.objects["dude.002"]
bpy.context.view_layer.update()

print("=== CoughRig Rest Bones ===")
for b in crig.data.bones:
    par = b.parent.name if b.parent else None
    h = tuple(round(x, 4) for x in b.head_local)
    t = tuple(round(x, 4) for x in b.tail_local)
    print(f"  {b.name:20s} par={str(par):18s} head={h} tail={t}")

print("\n=== CoughRig Facing & Batuk Keyframes ===")
act_batuk = bpy.data.actions["Batuk"]
fcurves = []
if hasattr(act_batuk, "fcurves") and len(act_batuk.fcurves) > 0:
    fcurves = list(act_batuk.fcurves)
elif hasattr(act_batuk, "layers"):
    for layer in act_batuk.layers:
        for strip in layer.strips:
            if hasattr(strip, "channelbags"):
                for cb in strip.channelbags:
                    fcurves.extend(list(cb.fcurves))

key_frames = sorted(set(round(kp.co[0], 2) for fc in fcurves for kp in fc.keyframe_points))
print("Batuk keyframe frames:", key_frames)
for fc in fcurves:
    pts = [(round(kp.co[0], 1), round(kp.co[1], 3)) for kp in fc.keyframe_points]
    if "head" in fc.data_path or "hand" in fc.data_path or "chest" in fc.data_path:
        print(f"  {fc.data_path}[{fc.array_index}]: {pts}")

# Check mesh front vs back (nose/eyes/feet)
verts = dude.data.vertices
print("dude.002 Y min/max:", min(v.co.y for v in verts), max(v.co.y for v in verts))
# Foot toe bone Y direction tells us which way character faces
toe_l = crig.data.bones["DEF-toe.L"]
print("DEF-toe.L head->tail:", tuple(round(x, 4) for x in (toe_l.tail_local - toe_l.head_local)))

# 2. Inspect Mixamo Armature rest pose & Walk frames
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=os.path.join(BASE, "LowPoly_Walking.fbx"))
mrig = bpy.data.objects["Armature"]
bpy.context.view_layer.update()

print("\n=== Mixamo Armature Rest Bones (world space) ===")
mw = mrig.matrix_world
for b in mrig.data.bones:
    par = b.parent.name if b.parent else None
    h = tuple(round(x, 4) for x in (mw @ b.head_local))
    t = tuple(round(x, 4) for x in (mw @ b.tail_local))
    print(f"  {b.name:28s} par={str(par):24s} head={h} tail={t}")

# Check frame 1 vs 49 pose similarity and foot world Z/Y across frames
for fr in [1, 13, 25, 37, 48, 49]:
    bpy.context.scene.frame_set(fr)
    hips = mrig.pose.bones["mixamorig:Hips"]
    lfoot = mrig.pose.bones["mixamorig:LeftFoot"]
    rfoot = mrig.pose.bones["mixamorig:RightFoot"]
    hw = tuple(round(x, 4) for x in (mw @ hips.head))
    lfw = tuple(round(x, 4) for x in (mw @ lfoot.head))
    rfw = tuple(round(x, 4) for x in (mw @ rfoot.head))
    print(f"Walk f{fr:2d}: hips={hw} Lfoot={lfw} Rfoot={rfw}")

# 3. Inspect TBVector materials & spatial orientation
bpy.ops.wm.read_factory_settings(use_empty=True)
with bpy.data.libraries.load(os.path.join(BASE, "TBVector - Exploded View", "TBVector.blend"), link=False) as (df, dt):
    dt.objects = list(df.objects)
for o in dt.objects:
    bpy.context.scene.collection.objects.link(o)
tb = bpy.data.objects["TBVector V2.2 with Suction Cup"]
bpy.context.view_layer.update()

print("\n=== TBVector Local & World Info ===")
print("loc:", tuple(round(v, 4) for v in tb.location), "rot:", tuple(round(v, 4) for v in tb.rotation_euler))
local_xs = [v.co.x for v in tb.data.vertices]
local_ys = [v.co.y for v in tb.data.vertices]
local_zs = [v.co.z for v in tb.data.vertices]
print(f"local bbox X=[{min(local_xs):.2f},{max(local_xs):.2f}] Y=[{min(local_ys):.2f},{max(local_ys):.2f}] Z=[{min(local_zs):.2f},{max(local_zs):.2f}]")

# Inspect key materials polygon centers (in current world space)
target_mats = ["0,255,0", "255,0,0", "255,255,0", "0,0,255", "TempelanBelakang", "Handgrip", "13,38,62", "Raspberry Pi", "MotherBoard"]
mat_idx_to_name = {i: (s.material.name if s.material else None) for i, s in enumerate(tb.material_slots)}
mat_polys = {m: [] for m in target_mats}
for p in tb.data.polygons:
    mname = mat_idx_to_name.get(p.material_index)
    if mname in mat_polys:
        mat_polys[mname].append((tb.matrix_world @ p.center, (tb.matrix_world.to_3x3() @ p.normal).normalized()))

for mname, plist in mat_polys.items():
    if plist:
        avg_c = sum((c for c, _ in plist), Vector((0, 0, 0))) / len(plist)
        avg_n = sum((n for _, n in plist), Vector((0, 0, 0))) / len(plist)
        mat = bpy.data.materials.get(mname)
        bsdf = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if mat and mat.node_tree else None
        bc = tuple(round(x, 3) for x in bsdf.inputs["Base Color"].default_value) if bsdf else None
        em = tuple(round(x, 3) for x in bsdf.inputs["Emission Color"].default_value) if bsdf and "Emission Color" in bsdf.inputs else None
        es = round(bsdf.inputs["Emission Strength"].default_value, 3) if bsdf and "Emission Strength" in bsdf.inputs else None
        print(f"  Mat '{mname}': polys={len(plist)} world_center={tuple(round(v,2) for v in avg_c)} avg_normal={tuple(round(v,2) for v in avg_n)} base={bc} emit={em} str={es}")
    else:
        print(f"  Mat '{mname}': 0 polys")
