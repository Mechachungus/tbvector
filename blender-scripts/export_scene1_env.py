"""
Export the Scene 1 clinic room + glass partition + animated CoughRig/dude.002 character
(frames 109..216 baked to 0..107 at 24 fps) from master.blend (read-only) to
website/public/models/scene1-env.glb (Draco-compressed).
Never modifies master.blend or any original file.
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

MASTER_BLEND = os.path.join(config.MASTER_OUTPUT_DIR, "master.blend")
OUT_GLB = os.path.join(config.WEBSITE_PUBLIC_DIR, "models", "scene1-env.glb")
OUT_META = os.path.join(config.WEBSITE_PUBLIC_DIR, "models", "scene1-env-meta.json")

START_FRAME = 109
END_FRAME = 216
COUGH_DETECT_FRAME = 165
FPS = 24


def blender_to_gltf(v: Vector) -> list[float]:
    return [round(float(v.x), 5), round(float(v.z), 5), round(float(-v.y), 5)]


def make_gltf_glass(mat_name: str, rgba=(0.82, 0.92, 0.93, 0.24)):
    mat = bpy.data.materials.get(mat_name)
    if not mat or not mat.node_tree:
        return
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (rgba[0], rgba[1], rgba[2], 1.0)
        bsdf.inputs["Roughness"].default_value = 0.08
        if "Alpha" in bsdf.inputs:
            bsdf.inputs["Alpha"].default_value = rgba[3]
        if "Transmission Weight" in bsdf.inputs:
            bsdf.inputs["Transmission Weight"].default_value = 0.0
    mat.blend_method = "BLEND"


def main():
    os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=MASTER_BLEND)
    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start = 0
    scene.frame_end = END_FRAME - START_FRAME

    # Capture reference Scene 1 camera transforms & TBVector mount before deleting helpers
    cam1 = bpy.data.objects.get("Camera_1_Wide")
    cam2 = bpy.data.objects.get("Camera_2_Cough")
    tb_root = bpy.data.objects.get("TBVector_Root")

    def cam_info(cam_obj):
        if not cam_obj:
            return None
        fwd = (cam_obj.matrix_world.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()
        tgt = cam_obj.location + fwd * 2.2
        return {
            "position": blender_to_gltf(cam_obj.location),
            "target": blender_to_gltf(tgt),
            "lens": round(float(cam_obj.data.lens), 2),
        }

    # Measure CoughRig mouth position at detection frame
    scene.frame_set(COUGH_DETECT_FRAME)
    bpy.context.view_layer.update()
    crig = bpy.data.objects.get("CoughRig")
    head_pb = crig.pose.bones.get("DEF-head") if crig else None
    mouth_world = (
        (crig.matrix_world @ head_pb.head) + Vector((0.0, 0.08, -0.02))
        if head_pb
        else Vector((0.0, -0.10, 1.66))
    )

    dev_front_w = tb_root.matrix_world @ Vector((0.0, -310.0, -25.0)) if tb_root else Vector((-0.601, -0.508, 1.543))

    meta = {
        "fps": FPS,
        "frameCount": END_FRAME - START_FRAME + 1,
        "durationSeconds": round((END_FRAME - START_FRAME) / float(FPS), 4),
        "coughDetectTimeSeconds": round((COUGH_DETECT_FRAME - START_FRAME) / float(FPS), 4),
        "coughMouthPos": blender_to_gltf(mouth_world),
        "defaultDeviceFrontPos": blender_to_gltf(dev_front_w),
        "defaultDeviceYawDeg": 158.0,
        "cameras": {
            "wide": cam_info(cam1),
            "cough": cam_info(cam2),
        },
    }

    # Bake CoughRig pose bones & object location across START_FRAME..END_FRAME -> shifted 0..N
    if not crig:
        raise RuntimeError("CoughRig not found in master.blend")

    # Select only CoughRig for baking
    bpy.ops.object.select_all(action="DESELECT")
    crig.select_set(True)
    bpy.context.view_layer.objects.active = crig

    # Sample evaluated object transform & pose bone matrices at each frame first
    sampled = []
    for f in range(START_FRAME, END_FRAME + 1):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        pose_mats = {}
        for pb in crig.pose.bones:
            pose_mats[pb.name] = pb.matrix_basis.copy()
        sampled.append((f - START_FRAME, crig.location.copy(), crig.rotation_euler.copy(), pose_mats))

    # Clear NLA tracks and create single clean baked Action
    if crig.animation_data is None:
        crig.animation_data_create()
    while crig.animation_data.nla_tracks:
        crig.animation_data.nla_tracks.remove(crig.animation_data.nla_tracks[0])

    baked_act = bpy.data.actions.new("Scene1_WalkAndCough")
    crig.animation_data.action = baked_act

    for f_out, loc, rot, pose_mats in sampled:
        scene.frame_set(f_out)
        crig.location = loc
        crig.rotation_euler = rot
        crig.keyframe_insert(data_path="location", frame=f_out)
        crig.keyframe_insert(data_path="rotation_euler", frame=f_out)
        for bname, mat_b in pose_mats.items():
            pb = crig.pose.bones.get(bname)
            if not pb:
                continue
            loc_b, rot_q, scale_b = mat_b.decompose()
            pb.location = loc_b
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = rot_q
            pb.scale = scale_b
            pb.keyframe_insert(data_path="location", frame=f_out)
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f_out)
            pb.keyframe_insert(data_path="scale", frame=f_out)

    # Remove all Scene 2 objects, Device objects, lights, cameras, and Hallway_Accent_Stripe
    keep_cols = {"Character", "Environment_Scene1"}
    remove_names = {"Hallway_Accent_Stripe", "Ceiling", "Hallway_Ceiling"}
    for obj in list(bpy.data.objects):
        in_keep = any(c.name in keep_cols for c in obj.users_collection)
        if not in_keep or obj.name in remove_names or obj.type in ("LIGHT", "CAMERA", "FONT"):
            bpy.data.objects.remove(obj, do_unlink=True)

    # Apply Mirror modifier on dude.002 (keeping Armature modifier intact so full symmetric mesh exports)
    dude = bpy.data.objects.get("dude.002")
    if dude:
        bpy.ops.object.select_all(action="DESELECT")
        dude.select_set(True)
        bpy.context.view_layer.objects.active = dude
        for mod in list(dude.modifiers):
            if mod.type == "MIRROR":
                bpy.ops.object.modifier_apply(modifier=mod.name)

        # Clean duplicate Material Output / Diffuse BSDF nodes on character materials so colors export accurately
        for slot in dude.material_slots:
            mat = slot.material
            if not mat or not mat.node_tree:
                continue
            nt = mat.node_tree
            bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if not bsdf:
                continue
            base_rgba = tuple(bsdf.inputs["Base Color"].default_value)
            rough = float(bsdf.inputs["Roughness"].default_value) if "Roughness" in bsdf.inputs else 0.55
            nt.nodes.clear()
            out_node = nt.nodes.new("ShaderNodeOutputMaterial")
            new_bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
            new_bsdf.inputs["Base Color"].default_value = base_rgba
            new_bsdf.inputs["Roughness"].default_value = rough
            new_bsdf.inputs["Metallic"].default_value = 0.0
            nt.links.new(new_bsdf.outputs["BSDF"], out_node.inputs["Surface"])

    # Remove all other actions (Walk, Batuk, Mixamo, RootMotion) so ONLY Scene1_WalkAndCough exports
    for act in list(bpy.data.actions):
        if act != baked_act:
            bpy.data.actions.remove(act, do_unlink=True)

    # Make glass materials clean glTF BLEND transparent
    for mat_name in ("Mat_Glass", "Mat_Glass_Clean", "Mat_Window_Glass", "Mat_Reception_Glass"):
        make_gltf_glass(mat_name)
    for m in bpy.data.materials:
        if "glass" in m.name.lower():
            make_gltf_glass(m.name, rgba=(0.82, 0.92, 0.94, 0.22))

    # Clear frame_start/end markers
    scene.timeline_markers.clear()
    scene.frame_set(0)
    bpy.context.view_layer.update()

    # Select all remaining objects for export
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(
        filepath=OUT_GLB,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_animations=True,
        export_bake_animation=True,
        export_materials="EXPORT",
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6,
        export_draco_position_quantization=12,
        export_draco_normal_quantization=10,
        export_draco_texcoord_quantization=10,
    )

    glb_bytes = os.path.getsize(OUT_GLB)
    meta["glbPath"] = config.repo_relpath(OUT_GLB)
    meta["glbBytes"] = glb_bytes
    with open(OUT_META, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)

    print(f"Exported {meta['glbPath']} ({glb_bytes} bytes)")
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
