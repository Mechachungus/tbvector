import bpy
import os
import math
from mathutils import Matrix, Vector

import sys
_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
import config

BASE = config.PROJECT_ROOT
OUT_DIR = config.MASTER_OUTPUT_DIR

BONE_MAP = [
    ("mixamorig:Hips", "DEF-hips"),
    ("mixamorig:Spine", "DEF-spine"),
    ("mixamorig:Spine2", "DEF-chest"),
    ("mixamorig:Neck", "DEF-neck"),
    ("mixamorig:Head", "DEF-head"),
    ("mixamorig:LeftShoulder", "DEF-shoulder.L"),
    ("mixamorig:LeftArm", "DEF-upper_arm.01.L"),
    ("mixamorig:LeftForeArm", "DEF-forearm.01.L"),
    ("mixamorig:LeftHand", "DEF-hand.L"),
    ("mixamorig:RightShoulder", "DEF-shoulder.R"),
    ("mixamorig:RightArm", "DEF-upper_arm.01.R"),
    ("mixamorig:RightForeArm", "DEF-forearm.01.R"),
    ("mixamorig:RightHand", "DEF-hand.R"),
    ("mixamorig:LeftUpLeg", "DEF-thigh.01.L"),
    ("mixamorig:LeftLeg", "DEF-shin.01.L"),
    ("mixamorig:LeftFoot", "DEF-foot.L"),
    ("mixamorig:LeftToeBase", "DEF-toe.L"),
    ("mixamorig:RightUpLeg", "DEF-thigh.01.R"),
    ("mixamorig:RightLeg", "DEF-shin.01.R"),
    ("mixamorig:RightFoot", "DEF-foot.R"),
    ("mixamorig:RightToeBase", "DEF-toe.R"),
]


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)

    # 1. Load CoughRig + dude.002 + Batuk from lowpoly_dude_batuk.blend
    with bpy.data.libraries.load(os.path.join(BASE, "lowpoly_dude_batuk.blend"), link=False) as (df, dt):
        dt.objects = ["CoughRig", "dude.002"]
        dt.actions = ["Batuk"]
    for o in dt.objects:
        bpy.context.scene.collection.objects.link(o)

    crig = bpy.data.objects["CoughRig"]
    dude = bpy.data.objects["dude.002"]
    act_batuk = bpy.data.actions["Batuk"]
    act_batuk.use_fake_user = True

    # Ensure all CoughRig pose bones use QUATERNION and start at identity rest
    for pb in crig.pose.bones:
        pb.rotation_mode = 'QUATERNION'
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)

    # 2. Import LowPoly_Walking.fbx into the scene temporarily
    existing_objs = set(bpy.data.objects.keys())
    bpy.ops.import_scene.fbx(filepath=os.path.join(BASE, "LowPoly_Walking.fbx"))
    new_objs = [bpy.data.objects[k] for k in bpy.data.objects.keys() if k not in existing_objs]
    mrig = next(o for o in new_objs if o.type == 'ARMATURE')
    bpy.context.view_layer.update()

    # Record rest world 3x3 rotations for both rigs
    m_world = mrig.matrix_world.copy()
    c_world = crig.matrix_world.copy()
    c_world_inv = c_world.inverted()

    m_rest_world_rot = {}
    c_rest_world_rot = {}
    for m_name, c_name in BONE_MAP:
        mb = mrig.data.bones[m_name]
        cb = crig.data.bones[c_name]
        m_rest_world_rot[m_name] = (m_world @ mb.matrix_local).to_3x3()
        c_rest_world_rot[c_name] = (c_world @ cb.matrix_local).to_3x3()

    m_hips_rest_world = m_world @ mrig.data.bones["mixamorig:Hips"].head_local
    c_hips_rest_world = c_world @ crig.data.bones["DEF-hips"].head_local

    # Measure Mixamo hips world position at frame 1 and frame 49
    scene = bpy.context.scene
    scene.frame_set(1)
    bpy.context.view_layer.update()
    hips_f1 = m_world @ mrig.pose.bones["mixamorig:Hips"].head
    scene.frame_set(49)
    bpy.context.view_layer.update()
    hips_f49 = m_world @ mrig.pose.bones["mixamorig:Hips"].head
    total_walk_delta_y = hips_f49.y - hips_f1.y
    print(f"Mixamo Hips delta Y (f1 -> f49): {total_walk_delta_y:.6f} m (speed = {abs(total_walk_delta_y)/48.0:.6f} m/frame = {abs(total_walk_delta_y)/2.0:.4f} m/s at 24fps)")

    # Create new Walk action on CoughRig
    if crig.animation_data is None:
        crig.animation_data_create()
    act_walk = bpy.data.actions.new(name="Walk")
    act_walk.use_fake_user = True
    crig.animation_data.action = act_walk

    # Bake frames 1..49
    for frame in range(1, 50):
        scene.frame_set(frame)
        bpy.context.view_layer.update()

        t = (frame - 1) / 48.0

        # Compute in-place hips world head target:
        # Remove linear Y drift from Mixamo hips, and keep vertical bob relative to rest
        hips_m_world = m_world @ mrig.pose.bones["mixamorig:Hips"].head
        delta_x = hips_m_world.x - m_hips_rest_world.x
        delta_y = (hips_m_world.y - hips_f1.y) - total_walk_delta_y * t
        delta_z = hips_m_world.z - m_hips_rest_world.z

        target_hips_world = Vector((
            c_hips_rest_world.x + delta_x,
            c_hips_rest_world.y + delta_y,
            c_hips_rest_world.z + delta_z,
        ))

        for m_name, c_name in BONE_MAP:
            mpb = mrig.pose.bones[m_name]
            cpb = crig.pose.bones[c_name]

            m_pose_world_rot = (m_world @ mpb.matrix).to_3x3()
            delta_rot_world = m_pose_world_rot @ m_rest_world_rot[m_name].inverted()
            c_target_world_rot = delta_rot_world @ c_rest_world_rot[c_name]

            # Build target matrix in CoughRig armature space
            c_target_arm_rot = (c_world_inv.to_3x3() @ c_target_world_rot).to_4x4()
            if c_name == "DEF-hips":
                pos_arm = c_world_inv @ target_hips_world
            else:
                pos_arm = cpb.matrix.translation.copy()
            c_target_arm_rot.translation = pos_arm

            cpb.matrix = c_target_arm_rot
            bpy.context.view_layer.update()

            if c_name == "DEF-hips":
                cpb.keyframe_insert(data_path="location", frame=frame)
            cpb.keyframe_insert(data_path="rotation_quaternion", frame=frame)

    # Check foot lowest Z across walk cycle on CoughRig mesh vertices
    depsgraph = bpy.context.evaluated_depsgraph_get()
    min_zs = []
    for frame in [1, 13, 25, 37, 49]:
        scene.frame_set(frame)
        depsgraph = bpy.context.evaluated_depsgraph_get()
        eval_obj = dude.evaluated_get(depsgraph)
        mesh_eval = eval_obj.to_mesh()
        zs = [(dude.matrix_world @ v.co).z for v in mesh_eval.vertices]
        min_zs.append((frame, round(min(zs), 4), round(max(zs), 4)))
        eval_obj.to_mesh_clear()
    print("Walk mesh Z min/max before floor offset:", min_zs)

    # Shift DEF-hips location Z so minimum foot Z across cycle rests near 0.0
    avg_min_z = sum(z[1] for z in min_zs) / len(min_zs)
    min_floor_z = min(z[1] for z in min_zs)
    print(f"Lowest mesh Z during walk: {min_floor_z:.4f} (avg min: {avg_min_z:.4f})")

    # Remove temporary FBX objects
    for o in new_objs:
        bpy.data.objects.remove(o, do_unlink=True)

    # Set up quick lighting & diagnostic cameras for visual check
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = 640
    scene.render.resolution_y = 480
    world = bpy.data.worlds.new("DiagWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.35, 0.35, 0.38, 1.0)

    # Sun light
    sun_data = bpy.data.lights.new("Sun", type='SUN')
    sun_data.energy = 3.0
    sun_obj = bpy.data.objects.new("Sun", sun_data)
    scene.collection.objects.link(sun_obj)
    sun_obj.rotation_euler = (math.radians(50), math.radians(15), math.radians(-30))

    # Floor plane at Z=0
    bpy.ops.mesh.primitive_plane_add(size=6, location=(0, 0, 0))
    floor = bpy.context.active_object
    floor.name = "DiagFloor"

    # Two diagnostic cameras: Front-3/4 and Side
    def make_cam(name, loc, target=(0, 0, 0.95)):
        cdata = bpy.data.cameras.new(name)
        cobj = bpy.data.objects.new(name, cdata)
        scene.collection.objects.link(cobj)
        cobj.location = loc
        direction = Vector(target) - Vector(loc)
        cobj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        return cobj

    cam_34 = make_cam("DiagCam34", (1.6, -2.4, 1.35))
    cam_side = make_cam("DiagCamSide", (2.6, 0.0, 1.05))

    for frame in [1, 13, 25, 37]:
        scene.frame_set(frame)
        scene.camera = cam_34
        scene.render.filepath = os.path.join(OUT_DIR, f"diag_walk_34_f{frame:02d}.png")
        bpy.ops.render.render(write_still=True)

        scene.camera = cam_side
        scene.render.filepath = os.path.join(OUT_DIR, f"diag_walk_side_f{frame:02d}.png")
        bpy.ops.render.render(write_still=True)

    # Save test blend
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT_DIR, "test_walk_retarget.blend"))
    print("Done retargeting and rendering walk diagnostics.")


if __name__ == "__main__":
    main()
