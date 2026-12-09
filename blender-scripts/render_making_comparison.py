"""
Render matched before/after exploded comparison stills from master.blend (read-only):
  - img/making/exploded-shaded.webp (EEVEE shaded, idle green display/LED, frame 334, 1600x900)
  - img/making/exploded-wire.webp   (Same camera/frame/resolution/background, thick dark wireframe)
Both images are framed identically with the exploded stack horizontally centered and filling ~87%
of frame height. Never modifies master.blend or any original file.
"""

import json
import os
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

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


def make_emissive_mat(name, color, strength=0.14):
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


def set_idle_green_device_state():
    """Force front display ('13,38,62'), status LED ('0,255,0'), and point light back to green idle."""
    green_rgba = (0.04, 0.90, 0.20, 1.0)
    green_emit = (0.02, 0.85, 0.18, 1.0)
    display_base = (0.015, 0.12, 0.08, 1.0)
    display_emit = (0.01, 0.35, 0.14, 1.0)

    for mat_name, base_col, emit_col, emit_str in (
        ("0,255,0", green_rgba, green_emit, 2.2),
        ("13,38,62", display_base, display_emit, 0.45),
    ):
        mat = bpy.data.materials.get(mat_name)
        if not mat or not mat.node_tree:
            continue
        if mat.node_tree.animation_data:
            mat.node_tree.animation_data_clear()
        if mat.animation_data:
            mat.animation_data_clear()
        bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf:
            bsdf.inputs["Base Color"].default_value = base_col
            bsdf.inputs["Emission Color"].default_value = emit_col
            bsdf.inputs["Emission Strength"].default_value = emit_str

    status_light = bpy.data.objects.get("TBVector_Status_Light")
    if status_light and status_light.data:
        if status_light.data.animation_data:
            status_light.data.animation_data_clear()
        status_light.data.color = (0.05, 1.0, 0.25)
        status_light.data.energy = 0.25


def center_and_fit_camera(scene, cam_obj, parts, target_height_frac=0.87):
    """Keep cam_obj's exact orientation, adjusting only distance & lens shift so parts sit centered at 87% height."""
    deps = bpy.context.evaluated_depsgraph_get()
    world_pts = []
    for obj in parts:
        eo = obj.evaluated_get(deps)
        mesh = eo.to_mesh()
        m = eo.matrix_world
        step = max(1, len(mesh.vertices) // 600)
        for idx in range(0, len(mesh.vertices), step):
            world_pts.append(m @ mesh.vertices[idx].co)
        eo.to_mesh_clear()

    def measure_ndc():
        xs, ys = [], []
        for p in world_pts:
            co = world_to_camera_view(scene, cam_obj, p)
            xs.append(co.x)
            ys.append(co.y)
        return min(xs), max(xs), min(ys), max(ys)

    aspect = 16.0 / 9.0
    fwd = (cam_obj.matrix_world.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()
    mean_pt = sum(world_pts, Vector((0.0, 0.0, 0.0))) / len(world_pts)

    # First scale camera distance along its forward ray so height fills ~87% of frame
    _, _, y0, y1 = measure_ndc()
    cur_h = max(0.05, y1 - y0)
    cur_dist = (mean_pt - cam_obj.location).length
    desired_dist = cur_dist * (cur_h / target_height_frac)
    cam_obj.location = mean_pt - fwd * desired_dist
    bpy.context.view_layer.update()

    # Then adjust camera shift_x / shift_y (pure framing shift) to center NDC X and Y at 0.500
    for _ in range(3):
        x0, x1, y0, y1 = measure_ndc()
        cx = 0.5 * (x0 + x1)
        cy = 0.5 * (y0 + y1)
        cam_obj.data.shift_x += cx - 0.5
        cam_obj.data.shift_y += (cy - 0.5) / aspect
        bpy.context.view_layer.update()

    return measure_ndc()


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

    # Clear camera location/shift animations so our centered framing sticks cleanly
    if cam3.animation_data:
        cam3.animation_data_clear()
    if cam3.data.animation_data:
        cam3.data.animation_data_clear()

    # Remove all callout labels so geometry is completely unobstructed
    for obj in list(bpy.data.objects):
        if obj.name.startswith("Label_"):
            bpy.data.objects.remove(obj, do_unlink=True)

    parts = [bpy.data.objects[n] for n in PART_NAMES if n in bpy.data.objects]

    # Set idle green display/LED state and identical plain background
    set_idle_green_device_state()
    set_plain_bg(scene, color=(0.79, 0.85, 0.84), strength=0.95)
    configure_webp(scene, OUT_SHADED, samples=24)

    # Center horizontally and fill ~87% of image height
    x0, x1, y0, y1 = center_and_fit_camera(scene, cam3, parts, target_height_frac=0.87)
    print(f"Framed NDC bounds: x=[{x0:.3f}, {x1:.3f}] y=[{y0:.3f}, {y1:.3f}]")

    # 1. Shaded render (EEVEE)
    bpy.ops.render.render(write_still=True)

    # 2. Wireframe render from the EXACT same camera, frame, resolution & plain background
    clay_mat = make_flat_mat("WireCompare_Clay", (0.86, 0.90, 0.89), roughness=0.72)
    wire_mat = make_emissive_mat("WireCompare_Edge", (0.04, 0.11, 0.15), strength=0.12)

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
        # 0.65 mm thick edges read crisply on 1600x900 and mobile viewports
        mod.thickness = 0.65
        mod.offset = 0.03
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
        "ndc_x": [round(x0, 3), round(x1, 3)],
        "ndc_y": [round(y0, 3), round(y1, 3)],
    }
    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print("Compare report:", json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
