import bpy
import os
from mathutils import Vector

import sys
_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
import config

BASE = config.PROJECT_ROOT
SLICING_BLEND = os.path.join(BASE, "TBVector - Exploded View", "TBVector - 3D Slicing.blend")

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

utuh = bpy.data.objects["TBVector | Model utuh"]
utuh_verts = [utuh.matrix_world @ v.co for v in utuh.data.vertices]
utuh_set = set((round(v.x, 1), round(v.y, 1), round(v.z, 1)) for v in utuh_verts)
print(f"TBVector | Model utuh: {len(utuh.data.vertices)} verts, {len(utuh.data.polygons)} polys")

parts = [
    "05 | Lengan dan dudukan suction cup",
    "06 | Penutup atas",
    "Papan Raspberry Pi",
    "07 | Modul depan",
    "Rangkaian elektronik bawah",
    "Bodi utama",
    "08 | Pelat bawah",
]

total_part_verts = 0
total_part_polys = 0
print("\n=== Checking 7 Exploded Parts vs Model Utuh ===")
for pname in parts:
    obj = bpy.data.objects[pname]
    total_part_verts += len(obj.data.vertices)
    total_part_polys += len(obj.data.polygons)
    # Sample first 50 vertex world coords and find constant offset matching utuh_set?
    # Better: find centroid of obj vertices vs centroid of matching material/geometry, OR match via bounding boxes of slicing sets!
    pts = [obj.matrix_world @ v.co for v in obj.data.vertices]
    xs = [p.x for p in pts]
    ys = [p.y for p in pts]
    zs = [p.z for p in pts]
    print(f"  {pname:36s}: verts={len(pts):5d} polys={len(obj.data.polygons):5d} loc={tuple(round(v,4) for v in obj.location)}")
    print(f"     exploded world bbox X=[{min(xs):.3f},{max(xs):.3f}] Y=[{min(ys):.3f},{max(ys):.3f}] Z=[{min(zs):.3f},{max(zs):.3f}]")

print(f"\nSum of 7 parts: verts={total_part_verts} polys={total_part_polys} (Model utuh: {len(utuh.data.vertices)} verts, {len(utuh.data.polygons)} polys)")

# Check exact assembled offsets by comparing with 05/06/07/08 Sisi lepas+ditampilkan & internal components in Komponen di sekitar irisan
# Wait: we can find the EXACT translation offset of each part by checking which offset puts all its vertices inside utuh_set!
print("\n=== Searching exact integer/0.1mm assembled offsets matching Model Utuh ===")
# Actually, let's check Raspberry Pi & Rangkaian elektronik in 'Komponen di sekitar irisan' (which has assembled geometry!)
komp05 = bpy.data.objects["Komponen di sekitar irisan"]
komp06 = bpy.data.objects["Komponen di sekitar irisan.001"]

# Compare vertex sets by material! For each part, pick its rarest used material (e.g. 'Raspberry Pi', '13,38,62', 'BasePalingBawah', 'TempelanBelakang', '184,140,100')
# and compute bounding box of those polygons in Model utuh vs in the part!
utuh_mat_pts = {}
for p in utuh.data.polygons:
    m = utuh.material_slots[p.material_index].material
    if m:
        utuh_mat_pts.setdefault(m.name, []).append(utuh.matrix_world @ p.center)

for pname in parts:
    obj = bpy.data.objects[pname]
    obj_mat_pts = {}
    for p in obj.data.polygons:
        m = obj.material_slots[p.material_index].material
        if m:
            obj_mat_pts.setdefault(m.name, []).append(obj.matrix_world @ p.center)
    # Find a material whose polygon count matches between obj and utuh
    matches = []
    for mname, pts in obj_mat_pts.items():
        if mname in utuh_mat_pts and len(pts) == len(utuh_mat_pts[mname]):
            c_obj = sum(pts, Vector((0, 0, 0))) / len(pts)
            c_utuh = sum(utuh_mat_pts[mname], Vector((0, 0, 0))) / len(utuh_mat_pts[mname])
            matches.append((mname, len(pts), c_utuh - c_obj))
    if matches:
        mname, cnt, delta = matches[0]
        # Verify with all matching materials
        all_deltas = [tuple(round(x, 4) for x in d) for _, _, d in matches[:5]]
        assembled_loc = obj.location + delta
        print(f"  {pname:36s}: matched '{mname}' ({cnt} polys) -> delta_to_assembled={tuple(round(x,4) for x in delta)}, assembled_loc={tuple(round(x,4) for x in assembled_loc)}")
        # Check if multiple materials agree
        if len(set(all_deltas)) > 1:
            print(f"     other deltas: {all_deltas}")
    else:
        # Fallback: compare against 06 | Sisi yang ditampilkan + lepas bbox
        print(f"  {pname:36s}: NO exact poly-count material match; checking top-5 material counts...")
        for mname, pts in sorted(obj_mat_pts.items(), key=lambda kv: -len(kv[1]))[:5]:
            ucnt = len(utuh_mat_pts.get(mname, []))
            print(f"     {mname}: obj={len(pts)} vs utuh={ucnt}")

# Check cut-surface materials
print("\n=== Cut-surface materials ===")
for m in bpy.data.materials:
    if "irisan" in m.name.lower():
        bsdf = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if m.node_tree else None
        bc = tuple(round(x, 3) for x in bsdf.inputs["Base Color"].default_value) if bsdf else None
        print(f"  {m.name}: base_color={bc}")
