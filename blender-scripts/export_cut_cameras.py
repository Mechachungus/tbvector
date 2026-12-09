"""
Export the 4 cross-section reference cameras (Cam_Irisan_05..08) from master.blend (read-only)
converted into tbvector.glb Y-up meter coordinates -> website/public/models/cut-cameras.json.
"""

import json
import math
import os
import bpy
from mathutils import Vector

import sys
_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
import config
from export_tbvector_glb import ASM_CENTER_MM

MASTER_BLEND = os.path.join(config.MASTER_OUTPUT_DIR, "master.blend")
OUT_JSON = os.path.join(config.WEBSITE_PUBLIC_DIR, "models", "cut-cameras.json")

SECTIONS = [
    ("05", "Cam_Irisan_05", "05 | Sisi yang ditampilkan"),
    ("06", "Cam_Irisan_06", "06 | Sisi yang ditampilkan"),
    ("07", "Cam_Irisan_07", "07 | Sisi yang ditampilkan"),
    ("08", "Cam_Irisan_08", "08 | Sisi yang ditampilkan"),
]

# Explorer Canvas uses fov = 38 deg; master.blend Cam_Irisan uses lens 42mm on 36x20.25mm (vfov ~27.1 deg)
EXPLORER_FOV_DEG = 38.0
EXPLORER_DIST_FACTOR = 0.60  # Match cut framing cleanly without Blender's callout-label margin


def mm_to_gltf_yup(v_mm: Vector) -> list[float]:
    bm = (v_mm - ASM_CENTER_MM) * 0.001
    return [round(bm.x, 5), round(bm.z, 5), round(-bm.y, 5)]


def main():
    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=MASTER_BLEND)

    tb_align = bpy.data.objects.get("TBVector_Slicing_Origin")
    if not tb_align:
        raise RuntimeError("TBVector_Slicing_Origin not found in master.blend")
    inv_align = tb_align.matrix_world.inverted()

    out = {"fovDeg": EXPLORER_FOV_DEG, "sections": {}}

    for sid, cam_name, shown_name in SECTIONS:
        cam = bpy.data.objects.get(cam_name)
        shown = bpy.data.objects.get(shown_name)
        if not cam or not shown:
            raise RuntimeError(f"Missing {cam_name} or {shown_name} in master.blend")

        # Cut geometry bounding center in master.blend world space
        pts = [tb_align.matrix_world @ (shown.matrix_basis @ v.co) for v in shown.data.vertices]
        mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        cut_w = (mn + mx) * 0.5

        # Exact reference ray direction from Cam_Irisan_XX
        fwd_w = (cam.matrix_world.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()
        depth_w = max(0.25, (cut_w - cam.location).dot(fwd_w))

        pos_mm = inv_align @ cam.location
        cut_mm = inv_align @ cut_w
        dir_vec = (Vector(mm_to_gltf_yup(pos_mm)) - Vector(mm_to_gltf_yup(cut_mm))).normalized()

        # Convert Blender camera vertical FOV to Explorer fov=38 distance (along exact ref angle)
        sensor_h = cam.data.sensor_width * (9.0 / 16.0)
        vfov_rad = 2.0 * math.atan(sensor_h / (2.0 * cam.data.lens))
        fov_scale = math.tan(vfov_rad * 0.5) / math.tan(math.radians(EXPLORER_FOV_DEG) * 0.5)
        dist_gltf = (Vector(mm_to_gltf_yup(pos_mm)) - Vector(mm_to_gltf_yup(cut_mm))).length * fov_scale * EXPLORER_DIST_FACTOR
        dist_gltf = max(0.24, min(0.46, dist_gltf))

        tgt_gltf = Vector(mm_to_gltf_yup(cut_mm))
        pos_gltf = tgt_gltf + dir_vec * dist_gltf

        out["sections"][sid] = {
            "sourceCamera": cam_name,
            "position": [round(v, 5) for v in pos_gltf],
            "target": [round(v, 5) for v in tgt_gltf],
        }

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)
    print(f"Wrote {config.repo_relpath(OUT_JSON)}")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
