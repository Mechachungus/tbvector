import bpy
import bmesh
import os

import sys
_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
import config

BASE = config.PROJECT_ROOT

# 1. Check lowpoly_dude.blend DEF bone constraints and rest pose
bpy.ops.wm.read_factory_settings(use_empty=True)
with bpy.data.libraries.load(os.path.join(BASE, "lowpoly_dude.blend"), link=False) as (df, dt):
    dt.objects = ["rig", "dude.002"]
for o in dt.objects:
    bpy.context.scene.collection.objects.link(o)
rig = bpy.data.objects["rig"]
def_bones = [b for b in rig.pose.bones if b.name.startswith("DEF-")]
def_with_constraints = sum(1 for b in def_bones if len(b.constraints) > 0)
print(f"lowpoly_dude rig: {len(def_bones)} DEF bones, {def_with_constraints} have constraints")
sample_c = [
    (b.name, [c.type for c in b.constraints])
    for b in def_bones
    if b.name in ("DEF-spine", "DEF-upper_arm.L", "DEF-upper_arm.L.001", "DEF-thigh.L", "DEF-head")
]
print("Sample DEF constraints on rig:", sample_c)
rig_def_names = [b.name for b in def_bones]
print(
    "Sample DEF bone names (arm/leg/spine) on rig:",
    [b for b in rig_def_names if any(k in b for k in ("spine", "thigh", "shin", "foot", "upper_arm", "forearm", "hand", "head", "neck", "shoulder", "hips", "chest"))],
)

# 2. Check lowpoly_dude_batuk.blend CoughRig bones & parent hierarchy
bpy.ops.wm.read_factory_settings(use_empty=True)
with bpy.data.libraries.load(os.path.join(BASE, "lowpoly_dude_batuk.blend"), link=False) as (df, dt):
    dt.objects = ["CoughRig", "dude.002"]
for o in dt.objects:
    bpy.context.scene.collection.objects.link(o)
crig = bpy.data.objects["CoughRig"]
print("\nCoughRig all 29 bones:", [b.name for b in crig.data.bones])
print("CoughRig constraints count:", sum(len(pb.constraints) for pb in crig.pose.bones))
rig_def_set = set(rig_def_names)
missing_in_rig = [b.name for b in crig.data.bones if b.name not in rig_def_set]
print("CoughRig bones NOT in Rigify rig DEF bones:", missing_in_rig)

# 3. Check LowPoly_Walking.fbx Hips world position across frames 1..49
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=os.path.join(BASE, "LowPoly_Walking.fbx"))
fbx_arm = bpy.data.objects["Armature"]
hips_pb = fbx_arm.pose.bones["mixamorig:Hips"]
for fr in [1, 13, 25, 37, 49]:
    bpy.context.scene.frame_set(fr)
    wpos = fbx_arm.matrix_world @ hips_pb.head
    print(f"FBX frame {fr}: Hips local={tuple(round(v, 3) for v in hips_pb.location)}, world_head={tuple(round(v, 4) for v in wpos)}")

# 4. Check TBVector.blend loose mesh islands & material shader structure
bpy.ops.wm.read_factory_settings(use_empty=True)
with bpy.data.libraries.load(os.path.join(BASE, "TBVector - Exploded View", "TBVector.blend"), link=False) as (df, dt):
    dt.objects = list(df.objects)
for o in dt.objects:
    bpy.context.scene.collection.objects.link(o)
tb = bpy.data.objects["TBVector V2.2 with Suction Cup"]
bm = bmesh.new()
bm.from_mesh(tb.data)
bm.verts.ensure_lookup_table()
visited = set()
islands = 0
for v in bm.verts:
    if v.index in visited:
        continue
    islands += 1
    stack = [v]
    visited.add(v.index)
    while stack:
        cur = stack.pop()
        for e in cur.link_edges:
            ov = e.other_vert(cur)
            if ov.index not in visited:
                visited.add(ov.index)
                stack.append(ov)
bm.free()
print(f"\nTBVector.blend mesh: {len(tb.data.vertices)} verts, {len(tb.data.polygons)} polys, {islands} disconnected mesh islands, {len(tb.material_slots)} material slots")

interesting_mats = []
for m in bpy.data.materials:
    if any(k in m.name.lower() for k in ("0,255,0", "255,0,0", "0,0,255", "255,255,0", "led", "screen", "layar", "rasp", "mother", "hand", "kuning", "202,209", "baut", "base")):
        nodes = [n.type for n in m.node_tree.nodes] if m.use_nodes and m.node_tree else []
        interesting_mats.append((m.name, nodes))
print("Sample TBVector materials:", interesting_mats[:25])

# Also check OBJ object/group headers without importing
obj_files = [
    os.path.join(BASE, "TBVector - Exploded View", "TBVector.obj"),
    os.path.join(BASE, "TBVector V2.2.obj"),
    os.path.join(BASE, "TBVector V2.2 with Suction Cup.obj"),
]
for of in obj_files:
    o_lines = []
    g_lines = []
    with open(of, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            if line.startswith("o "):
                o_lines.append(line.strip())
            elif line.startswith("g "):
                g_lines.append(line.strip())
    print(f"OBJ {os.path.basename(of)}: {len(o_lines)} 'o' lines {o_lines[:10]}, {len(g_lines)} 'g' lines {g_lines[:10]}")
