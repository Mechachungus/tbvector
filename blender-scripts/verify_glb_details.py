"""
Verify exported tbvector.glb visually in Blender:
1. Close-ups of part_rpi and part_07_front_module (decimation artifact check)
2. 4 Cross-section compositions (05-08) matching TBVector - Irisan 05-08.png logic
"""

import math
import os
import bpy
from mathutils import Vector

import sys
_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
import config

ROOT = config.PROJECT_ROOT
GLB_PATH = os.path.join(ROOT, "website", "public", "models", "tbvector.glb")
OUT_DIR = config.GLB_VERIFY_DIR


def look_at(cam, loc, target, lens=45.0):
    cam.data.lens = lens
    cam.data.clip_start = 0.005
    cam.location = Vector(loc)
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=GLB_PATH)

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = 16
    if hasattr(scene.eevee, "use_raytracing"):
        scene.eevee.use_raytracing = False
    scene.render.resolution_x = 960
    scene.render.resolution_y = 640
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "PNG"

    world = bpy.data.worlds.new("W")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.88, 0.91, 0.90, 1.0)
        bg.inputs[1].default_value = 0.85
    scene.world = world

    for lname, loc, e in [
        ("Key", (0.4, -0.5, 0.5), 14.0),
        ("Fill", (-0.5, -0.4, 0.25), 6.0),
        ("Rim", (0.0, 0.5, 0.4), 8.0),
    ]:
        ld = bpy.data.lights.new(lname, type="AREA")
        ld.energy = e
        ld.size = 0.4
        lo = bpy.data.objects.new(lname, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (-Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    cam_data = bpy.data.cameras.new("Cam")
    cam = bpy.data.objects.new("Cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    objs = {o.name: o for o in bpy.data.objects if o.type == "MESH"}

    def show_only(names):
        s = set(names)
        for n, o in objs.items():
            o.hide_render = n not in s

    # 1. Close-up of part_rpi
    show_only(["part_rpi"])
    rpi_pos = objs["part_rpi"].matrix_world.translation
    look_at(cam, rpi_pos + Vector((0.06, -0.09, 0.065)), rpi_pos, lens=55.0)
    scene.render.filepath = os.path.join(OUT_DIR, "closeup_rpi.png")
    bpy.ops.render.render(write_still=True)

    # 2. Close-up of part_07_front_module
    show_only(["part_07_front_module"])
    f_pos = objs["part_07_front_module"].matrix_world.translation
    look_at(cam, f_pos + Vector((0.08, -0.11, 0.04)), f_pos, lens=55.0)
    scene.render.filepath = os.path.join(OUT_DIR, "closeup_front.png")
    bpy.ops.render.render(write_still=True)

    # 3. Four cross-section checks matching Irisan reference
    parts_all = [
        "part_05_arm_mount",
        "part_06_top_cover",
        "part_rpi",
        "part_07_front_module",
        "part_electronics",
        "part_body",
        "part_08_bottom_plate",
    ]
    sec_configs = [
        ("05", ["part_05_arm_mount"], "section_05_shown", (0.20, -0.22, 0.14), (0.0, 0.04, 0.01)),
        ("06", ["part_06_top_cover"], "section_06_shown", (0.22, -0.22, 0.16), (0.01, -0.05, 0.0)),
        ("07", ["part_07_front_module"], "section_07_shown", (0.16, -0.26, 0.06), (0.01, -0.12, -0.02)),
        ("08", ["part_body", "part_08_bottom_plate", "part_electronics"], "section_08_shown", (0.22, -0.22, -0.04), (0.01, -0.06, -0.02)),
    ]
    for sid, hide_list, shown_name, cloc, ctgt in sec_configs:
        vis = [n for n in parts_all if n not in hide_list] + [shown_name]
        show_only(vis)
        look_at(cam, cloc, ctgt, lens=45.0)
        scene.render.filepath = os.path.join(OUT_DIR, f"section_{sid}.png")
        bpy.ops.render.render(write_still=True)

    print("Saved verification renders to", OUT_DIR)


if __name__ == "__main__":
    main()
