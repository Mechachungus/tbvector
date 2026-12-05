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
    dt.objects = list(df.objects)
for o in dt.objects:
    bpy.context.scene.collection.objects.link(o)
bpy.context.view_layer.update()

cams = [
    ("Kamera model utuh", "TBVector | Model utuh"),
    ("Kamera exploded view", "Papan Raspberry Pi"),
    ("Kamera irisan 05", "05 | Sisi yang ditampilkan"),
    ("Kamera irisan 06", "06 | Sisi yang ditampilkan"),
    ("Kamera irisan 07", "07 | Sisi yang ditampilkan"),
    ("Kamera irisan 08", "08 | Sisi yang ditampilkan"),
]

for cname, tname in cams:
    cam = bpy.data.objects[cname]
    tgt = bpy.data.objects[tname]
    corners = [tgt.matrix_world @ Vector(c) for c in tgt.bound_box]
    center = sum(corners, Vector((0, 0, 0))) / 8.0
    fwd = (cam.matrix_world.to_3x3() @ Vector((0, 0, -1))).normalized()
    right = (cam.matrix_world.to_3x3() @ Vector((1, 0, 0))).normalized()
    up = (cam.matrix_world.to_3x3() @ Vector((0, 1, 0))).normalized()
    to_c = center - cam.location
    dist = to_c.length
    print(f"{cname:22s}: loc={tuple(round(v,1) for v in cam.location)} fwd={tuple(round(v,3) for v in fwd)} right={tuple(round(v,3) for v in right)} up={tuple(round(v,3) for v in up)} dist_to_{tname[:12]}={dist:.1f}mm")
