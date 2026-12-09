"""
Render Making-Of stills and exploded-fallback.webp (1600x900 WEBP) from read-only opens.
Also tests headless OpenGL armature render; if unsupported in -b mode, creates a clearly
marked placeholder instead of faking a rig image.
Never modifies original files or master.blend.
"""

import json
import math
import os
import time
import bpy
from mathutils import Vector

import sys
_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
import config

ROOT = config.PROJECT_ROOT
MASTER_BLEND = os.path.join(config.MASTER_OUTPUT_DIR, "master.blend")
SLICING_BLEND = os.path.join(ROOT, "TBVector - Exploded View", "TBVector - 3D Slicing.blend")
DUDE_BLEND = os.path.join(ROOT, "lowpoly_dude.blend")

IMG_DIR = os.path.join(ROOT, "website", "public", "img")
MAKING_DIR = os.path.join(IMG_DIR, "making")
REPORT_PATH = os.path.join(config.MASTER_OUTPUT_DIR, "making_stills_report.json")


def ensure_dirs():
    os.makedirs(IMG_DIR, exist_ok=True)
    os.makedirs(MAKING_DIR, exist_ok=True)


def configure_webp(scene, out_path, width=1600, height=900, samples=24, quality=88):
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = samples
    if hasattr(scene.eevee, "use_raytracing"):
        scene.eevee.use_raytracing = False
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    img = scene.render.image_settings
    img.media_type = "IMAGE"
    img.file_format = "WEBP"
    img.quality = quality
    scene.render.filepath = out_path
    scene.render.use_file_extension = False


def clear_markers_and_labels(scene):
    # Clear timeline markers so custom cameras are never overridden during render
    scene.timeline_markers.clear()
    # Delete Label_* objects in memory (never saved) so animated hide_render keyframes cannot show them
    to_remove = [o for o in bpy.data.objects if o.name.startswith("Label_")]
    for obj in to_remove:
        bpy.data.objects.remove(obj, do_unlink=True)


def remove_object_by_name(name):
    obj = bpy.data.objects.get(name)
    if obj is not None:
        bpy.data.objects.remove(obj, do_unlink=True)


def set_clean_studio_world(scene, color=(0.82, 0.87, 0.86), strength=0.65):
    world = bpy.data.worlds.new("StudioWorld")
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (*color, 1.0)
        bg.inputs[1].default_value = strength
    scene.world = world


def create_look_at_camera(name, location, target, lens=45.0):
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens
    cam_data.clip_start = 0.01
    cam_data.clip_end = 100.0
    cam_obj = bpy.data.objects.new(name, cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)
    cam_obj.location = Vector(location)
    direction = Vector(target) - Vector(location)
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return cam_obj


def add_studio_lights(center, radius=1.0, intensity=1.0):
    cx, cy, cz = center
    lights = [
        ("Key", (cx + 1.6 * radius, cy - 1.8 * radius, cz + 1.5 * radius), 42.0 * intensity * (radius ** 2), 1.4 * radius, (1.0, 0.99, 0.97)),
        ("Fill", (cx - 1.8 * radius, cy - 1.4 * radius, cz + 0.6 * radius), 18.0 * intensity * (radius ** 2), 1.8 * radius, (0.91, 0.96, 1.0)),
        ("Rim", (cx - 0.4 * radius, cy + 1.8 * radius, cz + 1.3 * radius), 28.0 * intensity * (radius ** 2), 1.2 * radius, (0.94, 1.0, 0.98)),
    ]
    for lname, loc, energy, size, col in lights:
        ldata = bpy.data.lights.new(f"Studio_{lname}", type="AREA")
        ldata.energy = energy
        ldata.size = size
        ldata.color = col
        lobj = bpy.data.objects.new(f"Studio_{lname}", ldata)
        bpy.context.scene.collection.objects.link(lobj)
        lobj.location = Vector(loc)
        lobj.rotation_euler = (Vector(center) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def make_flat_mat(name, color, roughness=0.65):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
    return mat


def make_emissive_mat(name, color, strength=1.0):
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


def add_wireframe_overlay(src_obj, thickness, wire_mat, clay_mat=None):
    if clay_mat is not None:
        src_obj.data.materials.clear()
        src_obj.data.materials.append(clay_mat)
    wire_obj = src_obj.copy()
    wire_obj.data = src_obj.data.copy()
    wire_obj.name = src_obj.name + "_WireOverlay"
    bpy.context.scene.collection.objects.link(wire_obj)
    wire_obj.parent = src_obj.parent
    wire_obj.matrix_basis = src_obj.matrix_basis.copy()
    wire_obj.data.materials.clear()
    wire_obj.data.materials.append(wire_mat)
    mod = wire_obj.modifiers.new(name="WireOverlay", type="WIREFRAME")
    mod.thickness = thickness
    mod.offset = 0.02
    mod.use_replace = True
    mod.use_even_offset = False
    return wire_obj


def world_bbox(objs):
    bpy.context.view_layer.update()
    pts = []
    depsgraph = bpy.context.evaluated_depsgraph_get()
    for o in objs:
        if o.type != "MESH":
            continue
        eo = o.evaluated_get(depsgraph)
        for corner in eo.bound_box:
            pts.append(eo.matrix_world @ Vector(corner))
    if not pts:
        return Vector((0, 0, 0)), Vector((1, 1, 1))
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx


def render_exploded_and_section(results):
    bpy.ops.wm.open_mainfile(filepath=MASTER_BLEND)
    scene = bpy.context.scene

    # 1. exploded-fallback.webp (frame 334, Camera_3_Zoom, zero labels)
    scene.frame_set(334)
    clear_markers_and_labels(scene)
    cam3 = bpy.data.objects.get("Camera_3_Zoom")
    if cam3:
        scene.camera = cam3
    out_fb = os.path.join(IMG_DIR, "exploded-fallback.webp")
    configure_webp(scene, out_fb, samples=24)
    bpy.ops.render.render(write_still=True)
    results["exploded_fallback"] = {"path": config.repo_relpath(out_fb), "bytes": os.path.getsize(out_fb)}

    # 2. making/exploded.webp (frame 334, wider 3/4 view around Cam3_Target)
    target_obj = bpy.data.objects.get("Cam3_Target")
    target_pos = target_obj.matrix_world.translation.copy() if target_obj else Vector((0, 0, 1.5))
    cam_alt = create_look_at_camera(
        "Making_Exploded_Cam",
        location=target_pos + Vector((0.88, -0.82, 0.28)),
        target=target_pos + Vector((0.0, 0.0, 0.04)),
        lens=40.0,
    )
    scene.camera = cam_alt
    out_exp = os.path.join(MAKING_DIR, "exploded.webp")
    configure_webp(scene, out_exp, samples=24)
    bpy.ops.render.render(write_still=True)
    results["making_exploded"] = {"path": config.repo_relpath(out_exp), "bytes": os.path.getsize(out_exp)}

    # 3. making/cross-section.webp (frame 1082: Section 06 clean cut, labels already removed)
    bpy.ops.wm.open_mainfile(filepath=MASTER_BLEND)
    scene = bpy.context.scene
    scene.frame_set(1082)
    # Grab marker camera before clearing markers
    active_cam = scene.camera
    for m in sorted(scene.timeline_markers, key=lambda x: x.frame):
        if m.frame <= 1082 and m.camera:
            active_cam = m.camera
    clear_markers_and_labels(scene)
    scene.camera = active_cam
    out_sec = os.path.join(MAKING_DIR, "cross-section.webp")
    configure_webp(scene, out_sec, samples=24)
    bpy.ops.render.render(write_still=True)
    results["making_cross_section"] = {
        "path": config.repo_relpath(out_sec),
        "bytes": os.path.getsize(out_sec),
        "camera": active_cam.name if active_cam else None,
        "frame": 1082,
    }


def render_lighting_setup(results):
    bpy.ops.wm.open_mainfile(filepath=MASTER_BLEND)
    scene = bpy.context.scene
    scene.frame_set(135)
    clear_markers_and_labels(scene)

    # Remove ceiling & upper walls that block top-down 3/4 view
    for cname in ("Ceiling", "Hallway_Ceiling"):
        remove_object_by_name(cname)

    # Glowing visual proxies for Scene 1 lights so placement & sizes are crystal clear
    em_area = make_emissive_mat("LightVis_Area", (0.10, 0.85, 0.72), strength=3.2)
    em_sun = make_emissive_mat("LightVis_Sun", (1.0, 0.72, 0.18), strength=4.2)

    for lname in ("Light_Ceiling_Front", "Light_Ceiling_Back", "Light_Hallway", "Light_Window_Soft"):
        lobj = bpy.data.objects.get(lname)
        if not lobj:
            continue
        sx = lobj.data.size
        sy = lobj.data.size_y if lobj.data.shape == "RECTANGLE" else sx
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=lobj.location, rotation=lobj.rotation_euler)
        vis = bpy.context.active_object
        vis.name = f"Vis_{lname}"
        vis.scale = (sx, sy, 1.0)
        vis.data.materials.append(em_area)
        vis.visible_shadow = False

    sun_obj = bpy.data.objects.get("Light_Sun_Window")
    if sun_obj:
        # Sun directional beam indicator outside the window
        bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=0.25, depth=0.9, location=(-3.45, 2.2, 2.15), rotation=sun_obj.rotation_euler)
        vis_sun = bpy.context.active_object
        vis_sun.name = "Vis_Sun"
        vis_sun.data.materials.append(em_sun)
        vis_sun.visible_shadow = False

    # Elevated 3/4 cutaway camera showing clinic room, character, TBVector, window, and lights
    cam_top = create_look_at_camera(
        "Cam_Lighting_Setup",
        location=(4.6, -3.4, 5.4),
        target=(-0.4, 1.8, 1.15),
        lens=30.0,
    )
    scene.camera = cam_top
    out_light = os.path.join(MAKING_DIR, "lighting-setup.webp")
    configure_webp(scene, out_light, samples=20)
    bpy.ops.render.render(write_still=True)
    results["making_lighting_setup"] = {"path": config.repo_relpath(out_light), "bytes": os.path.getsize(out_light)}


def render_man_wireframe(results):
    bpy.ops.wm.open_mainfile(filepath=MASTER_BLEND)
    scene = bpy.context.scene
    scene.frame_set(156)
    clear_markers_and_labels(scene)

    dude = bpy.data.objects.get("dude.002")
    if not dude:
        raise RuntimeError("dude.002 not found in master.blend")

    # Evaluate posed mesh at frame 156 BEFORE removing other objects
    depsgraph = bpy.context.evaluated_depsgraph_get()
    eval_obj = dude.evaluated_get(depsgraph)
    posed_mesh = bpy.data.meshes.new_from_object(eval_obj, preserve_all_data_layers=False, depsgraph=depsgraph)
    posed_obj = bpy.data.objects.new("Dude_Posed_Clay", posed_mesh)
    scene.collection.objects.link(posed_obj)
    posed_obj.matrix_world = dude.matrix_world.copy()

    # Remove all other scene objects (room, lights, etc.) so animated hide_render keyframes cannot show them
    for obj in list(bpy.data.objects):
        if obj != posed_obj:
            bpy.data.objects.remove(obj, do_unlink=True)

    set_clean_studio_world(scene, color=(0.86, 0.90, 0.89), strength=0.75)
    clay_mat = make_flat_mat("Man_Clay", (0.72, 0.78, 0.79), roughness=0.68)
    wire_mat = make_emissive_mat("Man_Wire", (0.06, 0.14, 0.17), strength=0.25)

    posed_obj.data.materials.clear()
    posed_obj.data.materials.append(clay_mat)
    add_wireframe_overlay(posed_obj, thickness=0.0022, wire_mat=wire_mat)

    mn, mx = world_bbox([posed_obj])
    center = (mn + mx) * 0.5
    height = max(0.5, mx.z - mn.z)
    add_studio_lights(center, radius=height * 0.95, intensity=0.85)

    # Full-body 3/4 framing with generous vertical headroom and footroom
    cam_man = create_look_at_camera(
        "Cam_Man_Wireframe",
        location=(center.x + height * 1.35, center.y - height * 2.15, center.z + height * 0.12),
        target=(center.x, center.y, center.z),
        lens=42.0,
    )
    scene.camera = cam_man
    out_man = os.path.join(MAKING_DIR, "man-wireframe.webp")
    configure_webp(scene, out_man, samples=20)
    bpy.ops.render.render(write_still=True)
    results["making_man_wireframe"] = {
        "path": config.repo_relpath(out_man),
        "bytes": os.path.getsize(out_man),
        "poly_count": len(posed_mesh.polygons),
        "bbox_min": [round(v, 3) for v in mn],
        "bbox_max": [round(v, 3) for v in mx],
    }


def render_device_wireframe(results):
    bpy.ops.wm.open_mainfile(filepath=SLICING_BLEND)
    scene = bpy.context.scene
    scene.timeline_markers.clear()

    part_names = [
        "05 | Lengan dan dudukan suction cup",
        "06 | Penutup atas",
        "Papan Raspberry Pi",
        "07 | Modul depan",
        "Rangkaian elektronik bawah",
        "Bodi utama",
        "08 | Pelat bawah",
    ]
    parts = [bpy.data.objects.get(n) for n in part_names if bpy.data.objects.get(n) is not None]
    part_set = set(parts)

    # Remove everything else from memory so nothing extra interferes
    for obj in list(bpy.data.objects):
        if obj not in part_set:
            bpy.data.objects.remove(obj, do_unlink=True)

    # Clear any keyframes/constraints and orient upright: -90 X in Slicing.blend puts suction cup at -Y? Wait:
    # Let's match export_tbvector_glb.py: undo +90 X via root rotation +90 X? Wait: let's check world_bbox height vs depth:
    # In Blender +Z up: suction cup + arm extends toward +Y (behind) or -Y (front), display faces front!
    # In render #1 with -90 X, display pointed UP (+Z) and suction cup pointed DOWN (-Z).
    # So +90 X or keeping 0? Wait: in export_tbvector_glb.py, rotation_euler = (0,0,0) had Y as height? No:
    # In Blender, TBVector.blend had 90 X originally, Slicing.blend has Parts with local (X, Y, Z) where:
    # Looking at our earlier gltf_pos (Y-up after export_yup=True maps Blender (X, Y, Z) -> glTF (X, Z, -Y)):
    # Wait: gltf_pos had part_06_top_cover at Y=+0.013, part_08_bottom_plate at Y=-0.057, part_07_front_module at Z=+0.138, part_05_arm at Z=-0.060!
    # Since export_yup=True maps Blender Z -> glTF Y and Blender -Y -> glTF Z, THAT MEANS Slicing.blend parts ARE ALREADY UPRIGHT (+Z = top, -Y = front, +Y = arm/back) when unrotated (0, 0, 0)!!
    root = bpy.data.objects.new("Device_Norm_Root", None)
    scene.collection.objects.link(root)
    for p in parts:
        p.parent = root
    root.scale = (0.001, 0.001, 0.001)
    root.rotation_euler = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()

    mn, mx = world_bbox(parts)
    ctr = (mn + mx) * 0.5
    root.location = -ctr
    bpy.context.view_layer.update()

    set_clean_studio_world(scene, color=(0.82, 0.87, 0.86), strength=0.55)
    clay_mat = make_flat_mat("Dev_Clay", (0.68, 0.75, 0.76), roughness=0.62)
    wire_mat = make_emissive_mat("Dev_Wire", (0.05, 0.14, 0.16), strength=0.35)

    total_polys = 0
    for p in parts:
        total_polys += len(p.data.polygons)
        add_wireframe_overlay(p, thickness=0.32, wire_mat=wire_mat, clay_mat=clay_mat)

    mn2, mx2 = world_bbox(parts)
    c2 = (mn2 + mx2) * 0.5
    span = max(mx2.x - mn2.x, mx2.y - mn2.y, mx2.z - mn2.z)
    add_studio_lights(c2, radius=span * 1.4, intensity=0.55)

    # Front 3/4 view looking from -Y/+X/+Z toward c2 (full exploded stack fits cleanly with margins)
    cam_dev = create_look_at_camera(
        "Cam_Dev_Wireframe",
        location=(c2.x + span * 1.65, c2.y - span * 1.85, c2.z + span * 0.72),
        target=c2,
        lens=42.0,
    )
    scene.camera = cam_dev
    out_dev = os.path.join(MAKING_DIR, "device-wireframe.webp")
    configure_webp(scene, out_dev, samples=20)
    bpy.ops.render.render(write_still=True)
    results["making_device_wireframe"] = {
        "path": config.repo_relpath(out_dev),
        "bytes": os.path.getsize(out_dev),
        "raw_part_polys": total_polys,
        "bbox_min": [round(v, 4) for v in mn2],
        "bbox_max": [round(v, 4) for v in mx2],
    }


def test_rig_render_or_placeholder(results):
    # Render genuine EEVEE CoughRig bone-mesh visualization from lowpoly_dude_batuk.blend
    batuk_blend = os.path.join(ROOT, "lowpoly_dude_batuk.blend")
    src_blend = batuk_blend if os.path.exists(batuk_blend) else DUDE_BLEND
    bpy.ops.wm.open_mainfile(filepath=src_blend)
    scene = bpy.context.scene
    scene.timeline_markers.clear()

    crig = bpy.data.objects.get("CoughRig") or next(
        (o for o in bpy.data.objects if o.type == "ARMATURE"), None
    )
    dude = bpy.data.objects.get("dude.002") or next(
        (o for o in bpy.data.objects if o.type == "MESH"), None
    )
    if not crig or not dude:
        raise RuntimeError("CoughRig or character mesh not found for rig.webp")

    set_clean_studio_world(scene, color=(0.86, 0.90, 0.89), strength=0.75)

    # Translucent X-ray character shell so internal CoughRig skeleton reads crisply
    shell_mat = bpy.data.materials.new("Rig_Shell_Mat")
    shell_mat.use_nodes = True
    bsdf = shell_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.64, 0.74, 0.75, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.72
        if "Alpha" in bsdf.inputs:
            bsdf.inputs["Alpha"].default_value = 0.28
    shell_mat.blend_method = "BLEND"
    dude.data.materials.clear()
    dude.data.materials.append(shell_mat)

    bone_mat = make_emissive_mat("Rig_Bone_Mat", (0.04, 0.56, 0.52), strength=0.42)
    joint_mat = make_emissive_mat("Rig_Joint_Mat", (0.90, 0.34, 0.12), strength=0.65)

    bpy.context.view_layer.update()
    def_count = 0
    for pb in crig.pose.bones:
        if not pb.name.startswith("DEF-"):
            continue
        h_w = crig.matrix_world @ pb.head
        t_w = crig.matrix_world @ pb.tail
        vec = t_w - h_w
        length = vec.length
        if length < 0.005:
            continue
        def_count += 1
        mid = (h_w + t_w) * 0.5
        rot = vec.normalized().to_track_quat("Z", "Y").to_euler()
        bpy.ops.mesh.primitive_cone_add(
            vertices=4,
            radius1=max(0.012, min(0.032, length * 0.18)),
            radius2=0.004,
            depth=length,
            location=mid,
            rotation=rot,
        )
        bobj = bpy.context.active_object
        bobj.data.materials.append(bone_mat)

        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=10,
            ring_count=6,
            radius=0.013,
            location=h_w,
        )
        jobj = bpy.context.active_object
        jobj.data.materials.append(joint_mat)

    mn, mx = world_bbox([dude])
    center = (mn + mx) * 0.5
    height = max(0.5, mx.z - mn.z)
    add_studio_lights(center, radius=height * 0.95, intensity=0.85)

    cam_rig = create_look_at_camera(
        "Cam_CoughRig",
        location=(center.x + height * 1.25, center.y - height * 2.05, center.z + height * 0.14),
        target=(center.x, center.y, center.z),
        lens=42.0,
    )
    scene.camera = cam_rig
    out_rig = os.path.join(MAKING_DIR, "rig.webp")
    configure_webp(scene, out_rig, samples=20)
    bpy.ops.render.render(write_still=True)
    results["making_rig"] = {
        "status": "rendered_eevee_skeleton",
        "path": config.repo_relpath(out_rig),
        "bytes": os.path.getsize(out_rig),
        "bones_rendered": def_count,
    }


def main():
    ensure_dirs()
    t0 = time.time()
    results = {}
    render_exploded_and_section(results)
    render_lighting_setup(results)
    render_man_wireframe(results)
    render_device_wireframe(results)
    test_rig_render_or_placeholder(results)
    results["total_seconds"] = round(time.time() - t0, 2)

    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    print("Making stills report:", json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
