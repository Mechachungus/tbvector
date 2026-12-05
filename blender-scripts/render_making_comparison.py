"""
Render matched before/after exploded comparison stills from master.blend (read-only):
  - img/making/exploded-shaded.webp (EEVEE shaded, frame 334, Camera_3_Zoom, 1600x900)
  - img/making/exploded-wire.webp   (Same camera/frame/background, un-decimated 193,072 polys wireframe)
Never modifies master.blend or any original file.
"""

import json
import os
import bpy

import sys
_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
import config

ROOT = config.PROJECT_ROOT
MASTER_BLEND = os.path.join(config.MASTER_OUTPUT_DIR, "master.blend")
MAKING_DIR = os.path.join(ROOT, "website", "public", "img", "making")
OUT_SHADED = os.path.join(MAKING_DIR, "exploded-shaded.webp")
OUT_WIRE = os.path.join(MAKING_DIR, "exploded-wire.webp")
REPORT_PATH = os.path.join(config.MASTER_OUTPUT_DIR, "exploded_compare_report.json")

PART_NAMES = [
    "05 | Lengan dan dudukan suction cup",
    "06 | Penutup atas",
    "Papan Raspberry Pi",
    "07 | Modul depan",
    "Rangkaian elektronik bawah",
    "Bodi utama",
    "08 | Pelat bawah",
]


def set_plain_bg(scene, color=(0.79, 0.85, 0.84), strength=0.95):
    world = bpy.data.worlds.new("ComparePlainWorld")
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (*color, 1.0)
        bg.inputs[1].default_value = strength
    scene.world = world


def configure_webp(scene, filepath, samples=24):
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = samples
    if hasattr(scene.eevee, "use_raytracing"):
        scene.eevee.use_raytracing = False
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.render.resolution_percentage = 100
    img = scene.render.image_settings
    img.media_type = "IMAGE"
    img.file_format = "WEBP"
    img.quality = 90
    scene.render.filepath = filepath
    scene.render.use_file_extension = False


def make_flat_mat(name, color, roughness=0.65):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
    return mat


def make_emissive_mat(name, color, strength=0.35):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1.0)
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def main():
    os.makedirs(MAKING_DIR, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=MASTER_BLEND)
    scene = bpy.context.scene
    scene.frame_set(334)
    scene.timeline_markers.clear()

    cam3 = bpy.data.objects.get("Camera_3_Zoom")
    if not cam3:
        raise RuntimeError("Camera_3_Zoom not found in master.blend")
    scene.camera = cam3

    # Remove all callout labels so geometry is completely unobstructed
    for obj in list(bpy.data.objects):
        if obj.name.startswith("Label_"):
            bpy.data.objects.remove(obj, do_unlink=True)

    # Identical plain background for both shaded and wireframe images
    set_plain_bg(scene, color=(0.79, 0.85, 0.84), strength=0.95)

    # 1. Shaded render (EEVEE)
    configure_webp(scene, OUT_SHADED, samples=24)
    bpy.ops.render.render(write_still=True)

    # 2. Wireframe render from the EXACT same camera, frame, resolution & plain background
    parts = [bpy.data.objects[n] for n in PART_NAMES if n in bpy.data.objects]
    clay_mat = make_flat_mat("WireCompare_Clay", (0.76, 0.82, 0.81), roughness=0.7)
    wire_mat = make_emissive_mat("WireCompare_Edge", (0.06, 0.14, 0.18), strength=0.35)

    poly_sum = 0
    for obj in parts:
        poly_sum += len(obj.data.polygons)
        obj.data.materials.clear()
        obj.data.materials.append(clay_mat)

        wire_obj = obj.copy()
        wire_obj.data = obj.data.copy()
        wire_obj.name = obj.name + "_WireEdge"
        scene.collection.objects.link(wire_obj)
        wire_obj.parent = obj.parent
        wire_obj.matrix_basis = obj.matrix_basis.copy()
        wire_obj.data.materials.clear()
        wire_obj.data.materials.append(wire_mat)
        mod = wire_obj.modifiers.new("WireEdge", type="WIREFRAME")
        # Master.blend parts carry scale 0.001 (mm->m), so 0.32 in local mm = 0.32 mm wire
        mod.thickness = 0.32
        mod.offset = 0.02
        mod.use_replace = True
        mod.use_even_offset = False

    configure_webp(scene, OUT_WIRE, samples=24)
    bpy.ops.render.render(write_still=True)

    report = {
        "shaded_path": config.repo_relpath(OUT_SHADED),
        "shaded_bytes": os.path.getsize(OUT_SHADED),
        "wire_path": config.repo_relpath(OUT_WIRE),
        "wire_bytes": os.path.getsize(OUT_WIRE),
        "raw_part_polys": poly_sum,
        "camera": cam3.name,
        "frame": 334,
        "resolution": "1600x900",
    }
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print("Compare report:", json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
