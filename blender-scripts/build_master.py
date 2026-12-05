import bpy
import os
import math
from mathutils import Vector, Euler

import sys
_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
import config

BASE = config.PROJECT_ROOT
OUT_DIR = config.MASTER_OUTPUT_DIR

# Mixamo -> CoughRig bone mapping (parent-to-child order)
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

# Device constants (from TBVector.blend inspection)
TBV_ORIG_LOC = Vector((-377.8976, 23.4876, -7.0629))
TBV_ORIG_ROT = Euler((math.radians(90.0), 0.0, 0.0), 'XYZ')
# Center X (-420.1822), Back suction surface Y (259.7672), Center Z (76.6147) in original mm coords
TBV_SLICING_ALIGN_OFFSET = Vector((420.1822, -259.7672, -76.6147))
TBV_SCALE = 0.0015  # 1.5x real size (~26.6cm W x 44.9cm D x 19.0cm H) for clear camera readability

# Timeline constants (24 fps)
FPS = 24
WALK_CYCLES = 3.0
WALK_END_FRAME = 145          # 3 cycles * 48 frames = 144 frames (1..145)
BATUK_START_FRAME = 133       # 12-frame (0.5s) overlap blend with Walk
BATUK_END_FRAME = 242
SCENE_START = 1
SCENE_END = 240               # 10.0 seconds at 24 fps
COUGH_DETECT_FRAME = 165      # Just after first cough peak (~162-164)


def make_collection(name, parent=None):
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def move_to_collection(obj, target_col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    target_col.objects.link(obj)


def make_principled_mat(name, color, roughness=0.6, metallic=0.0, alpha=1.0, emit_color=None, emit_strength=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color[:3], 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
        if alpha < 1.0:
            bsdf.inputs["Alpha"].default_value = alpha
            if hasattr(mat, "surface_render_method"):
                mat.surface_render_method = 'BLENDED'
        if emit_color is not None and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (*emit_color[:3], 1.0)
            bsdf.inputs["Emission Strength"].default_value = emit_strength
    return mat


def add_box(name, size, location, col, mat=None, rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=location, rotation=rotation)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if mat:
        obj.data.materials.append(mat)
    move_to_collection(obj, col)
    return obj


def retarget_walk_onto_coughrig(crig):
    """Import LowPoly_Walking.fbx temporarily, bake in-place 'Walk' action (frames 1..49), clean up FBX."""
    for pb in crig.pose.bones:
        pb.rotation_mode = 'QUATERNION'
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)

    existing = set(bpy.data.objects.keys())
    bpy.ops.import_scene.fbx(filepath=os.path.join(BASE, "LowPoly_Walking.fbx"))
    fbx_objs = [bpy.data.objects[k] for k in bpy.data.objects.keys() if k not in existing]
    mrig = next(o for o in fbx_objs if o.type == 'ARMATURE')
    bpy.context.view_layer.update()

    m_world = mrig.matrix_world.copy()
    c_world = crig.matrix_world.copy()
    c_world_inv = c_world.inverted()

    m_rest_rot = {m: (m_world @ mrig.data.bones[m].matrix_local).to_3x3() for m, _ in BONE_MAP}
    c_rest_rot = {c: (c_world @ crig.data.bones[c].matrix_local).to_3x3() for _, c in BONE_MAP}

    m_hips_rest = m_world @ mrig.data.bones["mixamorig:Hips"].head_local
    c_hips_rest = c_world @ crig.data.bones["DEF-hips"].head_local

    scene = bpy.context.scene
    scene.frame_set(1)
    bpy.context.view_layer.update()
    hips_f1 = m_world @ mrig.pose.bones["mixamorig:Hips"].head

    scene.frame_set(49)
    bpy.context.view_layer.update()
    hips_f49 = m_world @ mrig.pose.bones["mixamorig:Hips"].head

    cycle_delta_y = hips_f49.y - hips_f1.y  # ~ -1.657465 m along -Y
    walk_speed_per_frame = abs(cycle_delta_y) / 48.0

    if crig.animation_data is None:
        crig.animation_data_create()
    act_walk = bpy.data.actions.new(name="Walk")
    act_walk.use_fake_user = True
    crig.animation_data.action = act_walk

    for frame in range(1, 50):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        t = (frame - 1) / 48.0

        hips_m = m_world @ mrig.pose.bones["mixamorig:Hips"].head
        dx = hips_m.x - m_hips_rest.x
        dy = (hips_m.y - hips_f1.y) - cycle_delta_y * t
        dz = hips_m.z - m_hips_rest.z

        target_hips_world = Vector((c_hips_rest.x + dx, c_hips_rest.y + dy, c_hips_rest.z + dz))

        for m_name, c_name in BONE_MAP:
            mpb = mrig.pose.bones[m_name]
            cpb = crig.pose.bones[c_name]
            delta_rot = (m_world @ mpb.matrix).to_3x3() @ m_rest_rot[m_name].inverted()
            c_target_world_rot = delta_rot @ c_rest_rot[c_name]
            mat_arm = (c_world_inv.to_3x3() @ c_target_world_rot).to_4x4()
            mat_arm.translation = (c_world_inv @ target_hips_world) if c_name == "DEF-hips" else cpb.matrix.translation.copy()
            cpb.matrix = mat_arm
            bpy.context.view_layer.update()
            if c_name == "DEF-hips":
                cpb.keyframe_insert(data_path="location", frame=frame)
            cpb.keyframe_insert(data_path="rotation_quaternion", frame=frame)

    # Remove FBX objects & orphaned FBX action/data
    fbx_act = mrig.animation_data.action if mrig.animation_data else None
    for o in fbx_objs:
        bpy.data.objects.remove(o, do_unlink=True)
    if fbx_act and fbx_act.users == 0:
        bpy.data.actions.remove(fbx_act)

    # Clear active action so NLA controls animation cleanly
    crig.animation_data.action = None
    return act_walk, abs(cycle_delta_y), walk_speed_per_frame


def bind_nla_slot(strip, obj):
    """Ensure Blender 5.x slotted action is properly bound on the NLA strip."""
    if hasattr(strip, "action_slot") and strip.action and hasattr(strip.action, "slots"):
        if strip.action_slot is None and len(strip.action.slots) > 0:
            for s in strip.action.slots:
                if s.target_id_type == 'OBJECT':
                    strip.action_slot = s
                    break


def setup_character_nla_and_path(crig, act_walk, act_batuk, speed_per_frame):
    """Sequence Walk -> Batuk in NLA and move CoughRig along -Y matching foot speed."""
    # Reset pose bones so NLA drives everything cleanly
    for pb in crig.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)

    ad = crig.animation_data
    ad.action = None

    t_walk = ad.nla_tracks.new()
    t_walk.name = "Track_Walk"
    s_walk = t_walk.strips.new("Walk", 1, act_walk)
    s_walk.action_frame_start = 1.0
    s_walk.action_frame_end = 49.0
    s_walk.repeat = WALK_CYCLES
    s_walk.frame_start = 1.0
    s_walk.frame_end = float(WALK_END_FRAME)
    s_walk.extrapolation = 'NOTHING'
    bind_nla_slot(s_walk, crig)

    t_batuk = ad.nla_tracks.new()
    t_batuk.name = "Track_Batuk"
    s_batuk = t_batuk.strips.new("Batuk", BATUK_START_FRAME, act_batuk)
    s_batuk.action_frame_start = 1.0
    s_batuk.action_frame_end = 110.0
    s_batuk.frame_start = float(BATUK_START_FRAME)
    s_batuk.frame_end = float(BATUK_END_FRAME)
    s_batuk.blend_in = 12.0
    s_batuk.blend_type = 'REPLACE'
    s_batuk.extrapolation = 'HOLD_FORWARD'
    bind_nla_slot(s_batuk, crig)

    # Move CoughRig along -Y at exact foot speed up to BATUK_START_FRAME, then ease-out to stop at Y=0.0
    # Distance walked from frame 1..133 at constant speed = 132 * speed_per_frame, plus ~half step settle (0.21m)
    settle_dist = 0.21
    start_y = 132 * speed_per_frame + settle_dist
    mid_y = settle_dist
    stop_y = 0.0
    z_floor_offset = 0.012  # Keeps shoe/foot soles cleanly on Z=0

    crig.location = (0.0, start_y, z_floor_offset)
    crig.keyframe_insert(data_path="location", frame=1)
    crig.location = (0.0, mid_y, z_floor_offset)
    crig.keyframe_insert(data_path="location", frame=BATUK_START_FRAME)
    crig.location = (0.0, stop_y, z_floor_offset)
    crig.keyframe_insert(data_path="location", frame=WALK_END_FRAME)

    # Set linear interpolation on frames 1..BATUK_START_FRAME so speed is strictly constant (no foot slide),
    # and ease-out from BATUK_START_FRAME -> WALK_END_FRAME during the blend.
    if ad.action is None:
        # In Blender 5.x, object keyframes can live in a separate action or NLA; keyframing location creates ad.action
        pass
    obj_act = ad.action
    if obj_act:
        obj_act.name = "CoughRig_RootMotion"
        fcurves = []
        if hasattr(obj_act, "fcurves") and len(obj_act.fcurves) > 0:
            fcurves = list(obj_act.fcurves)
        elif hasattr(obj_act, "layers"):
            for layer in obj_act.layers:
                for strip in layer.strips:
                    if hasattr(strip, "channelbags"):
                        for cb in strip.channelbags:
                            fcurves.extend(list(cb.fcurves))
        for fc in fcurves:
            if fc.data_path == "location" and fc.array_index == 1:
                kps = fc.keyframe_points
                if len(kps) >= 3:
                    kps[0].interpolation = 'LINEAR'
                    kps[1].interpolation = 'BEZIER'
                    kps[1].handle_left_type = 'VECTOR'
                    kps[1].handle_right_type = 'AUTO_CLAMPED'
                    kps[2].interpolation = 'BEZIER'
                    kps[2].handle_left_type = 'AUTO_CLAMPED'

    return start_y, speed_per_frame


def build_environment(col_env):
    """Build low-poly clinic waiting room in Environment_Scene1."""
    # Materials (calm clinic palette: light grey walls, warm light wood floor, muted teal accent)
    mat_floor = make_principled_mat("Clinic_Floor_Wood", (0.62, 0.50, 0.38), roughness=0.55)
    mat_wall = make_principled_mat("Clinic_Wall_Grey", (0.78, 0.80, 0.82), roughness=0.85)
    mat_ceiling = make_principled_mat("Clinic_Ceiling", (0.88, 0.89, 0.90), roughness=0.90)
    mat_trim = make_principled_mat("Clinic_Trim_White", (0.90, 0.91, 0.92), roughness=0.5)
    mat_accent = make_principled_mat("Clinic_Accent_Teal", (0.14, 0.44, 0.52), roughness=0.45)
    mat_desk_top = make_principled_mat("Clinic_Desk_Top", (0.86, 0.87, 0.88), roughness=0.35)
    mat_desk_wood = make_principled_mat("Clinic_Desk_Wood", (0.48, 0.36, 0.26), roughness=0.55)
    mat_metal = make_principled_mat("Clinic_Metal", (0.55, 0.57, 0.60), roughness=0.3, metallic=0.85)
    mat_glass = make_principled_mat("Clinic_Glass", (0.78, 0.90, 0.95), roughness=0.05, alpha=0.22)
    mat_pot = make_principled_mat("Clinic_Plant_Pot", (0.84, 0.82, 0.78), roughness=0.6)
    mat_leaf = make_principled_mat("Clinic_Plant_Leaf", (0.18, 0.45, 0.22), roughness=0.6)
    mat_soil = make_principled_mat("Clinic_Plant_Soil", (0.18, 0.12, 0.08), roughness=0.95)
    mat_poster = make_principled_mat("Clinic_Poster_Bg", (0.92, 0.94, 0.95), roughness=0.6)
    mat_poster_cross = make_principled_mat("Clinic_Poster_Teal", (0.12, 0.50, 0.56), roughness=0.5)

    # Room bounds: X in [-3.2, +3.2], Y in [-2.6, +6.6], Z in [0, 3.0]
    # Floor & Ceiling
    add_box("Floor", (6.6, 9.4, 0.1), (0.0, 2.0, -0.05), col_env, mat_floor)
    add_box("Ceiling", (6.6, 9.4, 0.1), (0.0, 2.0, 3.05), col_env, mat_ceiling)

    # Walls extend 0.10m into floor (-0.10..3.05) to prevent EEVEE shadow-bias light leaks at seams
    # Front wall (behind reception, Y = -2.65)
    add_box("Wall_Front", (6.8, 0.15, 3.15), (0.0, -2.65, 1.475), col_env, mat_wall)
    # Right wall (X = +3.25)
    add_box("Wall_Right", (0.15, 9.5, 3.15), (3.25, 2.0, 1.475), col_env, mat_wall)
    # Back wall with entrance doorway gap on center-right (X in [-0.7, +0.9], Z in [0, 2.3])
    add_box("Wall_Back_Left", (2.6, 0.15, 3.15), (-2.0, 6.65, 1.475), col_env, mat_wall)
    add_box("Wall_Back_Right", (2.4, 0.15, 3.15), (2.1, 6.65, 1.475), col_env, mat_wall)
    add_box("Wall_Back_Header", (1.6, 0.15, 0.75), (0.1, 6.65, 2.675), col_env, mat_wall)

    # Doorway frame trim around opening X in [-0.7, +0.9], Z in [0, 2.3]
    add_box("Doorframe_Left", (0.06, 0.20, 2.32), (-0.70, 6.65, 1.16), col_env, mat_trim)
    add_box("Doorframe_Right", (0.06, 0.20, 2.32), (0.90, 6.65, 1.16), col_env, mat_trim)
    add_box("Doorframe_Top", (1.68, 0.20, 0.08), (0.10, 6.65, 2.32), col_env, mat_trim)

    # Hallway behind the doorway (Y in [6.65, 10.65], X in [-1.25, +1.45], Z in [0, 2.85])
    add_box("Hallway_Floor", (2.8, 4.1, 0.1), (0.10, 8.65, -0.05), col_env, mat_floor)
    add_box("Hallway_Ceiling", (2.8, 4.1, 0.1), (0.10, 8.65, 2.90), col_env, mat_ceiling)
    add_box("Hallway_Wall_Left", (0.15, 4.1, 3.05), (-1.25, 8.65, 1.425), col_env, mat_wall)
    add_box("Hallway_Wall_Right", (0.15, 4.1, 3.05), (1.45, 8.65, 1.425), col_env, mat_wall)
    add_box("Hallway_Wall_Back", (2.85, 0.15, 3.05), (0.10, 10.65, 1.425), col_env, mat_wall)
    # Closed clinic corridor door & accent wainscot stripe on hallway back wall so it feels inhabited
    add_box("Hallway_Back_Door", (1.05, 0.05, 2.15), (0.10, 10.55, 1.075), col_env, mat_desk_wood)
    add_box("Hallway_Back_Door_Trim", (1.15, 0.04, 2.22), (0.10, 10.565, 1.11), col_env, mat_trim)
    add_box("Hallway_Accent_Stripe", (0.04, 3.9, 0.14), (-1.16, 8.65, 1.10), col_env, mat_accent)

    # Left wall (X = -3.25) with large window gap: Y in [0.4, 4.4], Z in [0.95, 2.45]
    add_box("Wall_Left_Front", (0.15, 3.1, 3.15), (-3.25, -1.15, 1.475), col_env, mat_wall)
    add_box("Wall_Left_Back", (0.15, 2.3, 3.15), (-3.25, 5.55, 1.475), col_env, mat_wall)
    add_box("Wall_Left_Sill", (0.15, 4.0, 1.05), (-3.25, 2.4, 0.425), col_env, mat_wall)
    add_box("Wall_Left_Header", (0.15, 4.0, 0.60), (-3.25, 2.4, 2.75), col_env, mat_wall)
    # Window frame & glass
    add_box("Window_Sill_Trim", (0.24, 4.08, 0.05), (-3.22, 2.4, 0.96), col_env, mat_trim)
    add_box("Window_Mullion_Mid", (0.08, 0.06, 1.5), (-3.25, 2.4, 1.7), col_env, mat_trim)
    add_box("Window_Glass", (0.02, 4.0, 1.5), (-3.25, 2.4, 1.7), col_env, mat_glass)

    # Reception Desk (kept compact on +X up to X=+0.55 so Camera_1_Wide has a clear view of TBVector & walk path)
    add_box("Reception_Desk_Body", (2.4, 0.65, 0.98), (-0.65, -1.38, 0.49), col_env, mat_desk_wood)
    add_box("Reception_Desk_Top", (2.52, 0.76, 0.06), (-0.65, -1.38, 1.01), col_env, mat_desk_top)
    add_box("Reception_Desk_AccentPanel", (2.0, 0.04, 0.70), (-0.65, -1.04, 0.50), col_env, mat_accent)
    # Small monitor on reception desk
    add_box("Desk_Monitor_Screen", (0.52, 0.04, 0.34), (0.12, -1.42, 1.32), col_env, mat_metal)
    add_box("Desk_Monitor_Stand", (0.12, 0.14, 0.16), (0.12, -1.42, 1.12), col_env, mat_metal)

    # Framed Glass Sneeze-Guard Partition on reception counter where TBVector suction-mounts!
    # Main straight glass pane at Y = -1.12 (X in [-0.35, +0.35]), plus angled check-in wing.
    # Main pane & posts are hidden from render during Camera_1_Wide (frames 1..129) so TBVector is unobstructed,
    # and unhidden at frame 130 for Camera_2_Cough.
    glass_main = add_box("Reception_Glass_Main", (0.70, 0.02, 1.05), (0.00, -1.12, 1.56), col_env, mat_glass)
    post_r = add_box("Reception_Glass_PostR", (0.05, 0.05, 1.08), (0.35, -1.12, 1.56), col_env, mat_metal)
    post_mid = add_box("Reception_Glass_PostMid", (0.05, 0.05, 1.08), (-0.35, -1.12, 1.56), col_env, mat_metal)
    for fg_obj in (glass_main, post_r, post_mid):
        fg_obj.hide_render = True
        fg_obj.keyframe_insert(data_path="hide_render", frame=1)
        fg_obj.keyframe_insert(data_path="hide_render", frame=129)
        fg_obj.hide_render = False
        fg_obj.keyframe_insert(data_path="hide_render", frame=130)

    wing_rot_z = math.radians(-22.0)
    wing_center = Vector((-0.78, -0.95, 1.56))
    add_box("Reception_Glass_Wing", (0.95, 0.02, 1.05), wing_center, col_env, mat_glass, rotation=(0, 0, wing_rot_z))
    add_box("Reception_Glass_PostL", (0.05, 0.05, 1.08), (-1.22, -0.77, 1.56), col_env, mat_metal)

    # Waiting-room chairs (4 chairs along right wall X = +2.45 facing -X)
    for i, cy in enumerate([0.6, 1.55, 2.5, 3.45]):
        cx = 2.55
        add_box(f"Chair_{i+1}_Seat", (0.50, 0.50, 0.07), (cx, cy, 0.44), col_env, mat_accent)
        add_box(f"Chair_{i+1}_Back", (0.07, 0.48, 0.46), (cx + 0.22, cy, 0.70), col_env, mat_accent)
        for lx, ly in [(-0.20, -0.20), (-0.20, 0.20), (0.20, -0.20), (0.20, 0.20)]:
            add_box(f"Chair_{i+1}_Leg_{lx}_{ly}", (0.04, 0.04, 0.42), (cx + lx, cy + ly, 0.21), col_env, mat_metal)

    # Low-poly potted plant near front-left corner (-2.55, -1.85)
    bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.18, radius2=0.25, depth=0.40, location=(-2.55, -1.85, 0.20))
    pot = bpy.context.active_object
    pot.name = "Plant_Pot"
    pot.data.materials.append(mat_pot)
    move_to_collection(pot, col_env)

    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.23, depth=0.04, location=(-2.55, -1.85, 0.39))
    soil = bpy.context.active_object
    soil.name = "Plant_Soil"
    soil.data.materials.append(mat_soil)
    move_to_collection(soil, col_env)

    leaf_offsets = [
        ((0.0, 0.0, 0.72), (0.0, 0.0, 0.0), (0.18, 0.18, 0.42)),
        ((0.14, 0.08, 0.65), (0.35, 0.45, 0.2), (0.14, 0.14, 0.36)),
        ((-0.15, 0.06, 0.66), (-0.30, -0.45, 0.4), (0.15, 0.15, 0.38)),
        ((0.05, -0.15, 0.62), (0.48, -0.25, 0.9), (0.14, 0.14, 0.34)),
        ((-0.06, 0.16, 0.64), (-0.42, 0.20, 1.4), (0.13, 0.13, 0.34)),
    ]
    for idx, (off, rot, sc) in enumerate(leaf_offsets):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1.0, location=(-2.55 + off[0], -1.85 + off[1], off[2]), rotation=rot)
        leaf = bpy.context.active_object
        leaf.name = f"Plant_Leaf_{idx+1}"
        leaf.scale = sc
        bpy.ops.object.transform_apply(scale=True)
        leaf.data.materials.append(mat_leaf)
        move_to_collection(leaf, col_env)

    # Framed health poster on right wall above chairs
    add_box("Poster_Frame", (0.04, 0.95, 1.20), (3.16, 2.0, 1.75), col_env, mat_metal)
    add_box("Poster_Canvas", (0.05, 0.87, 1.12), (3.15, 2.0, 1.75), col_env, mat_poster)
    add_box("Poster_Cross_V", (0.06, 0.14, 0.44), (3.145, 2.0, 1.85), col_env, mat_poster_cross)
    add_box("Poster_Cross_H", (0.06, 0.44, 0.14), (3.145, 2.0, 1.85), col_env, mat_poster_cross)
    add_box("Poster_Bar", (0.06, 0.56, 0.08), (3.145, 2.0, 1.42), col_env, mat_accent)

    return wing_center, wing_rot_z


def setup_device(col_dev, mount_pos, mount_rot_z):
    """Append TBVector.blend mesh intact under TBVector_Root, normalize origin/scale, and record exact transforms."""
    with bpy.data.libraries.load(os.path.join(BASE, "TBVector - Exploded View", "TBVector.blend"), link=False) as (df, dt):
        dt.objects = ["TBVector V2.2 with Suction Cup"]
    tb_obj = dt.objects[0]
    col_dev.objects.link(tb_obj)

    # Parent hierarchy:
    # TBVector_Root (world mount point & meter scale)
    #   -> TBVector_Slicing_Origin (mm offset so suction cup back sits at TBVector_Root local Y=0, X=0, Z=0)
    #       -> TBVector V2.2 with Suction Cup (unmodified original loc/rot/scale from TBVector.blend)
    tb_root = bpy.data.objects.new("TBVector_Root", None)
    tb_root.empty_display_type = 'ARROWS'
    tb_root.empty_display_size = 0.25
    col_dev.objects.link(tb_root)

    # In TBVector_Root local space, front of device is -Y, suction cup back is +Y.
    # To point the front toward the man (+Y rotated by mount_rot_z), rotate TBVector_Root by pi + mount_rot_z around Z!
    tb_root.location = mount_pos
    tb_root.rotation_euler = Euler((0.0, 0.0, math.pi + mount_rot_z), 'XYZ')
    tb_root.scale = (TBV_SCALE, TBV_SCALE, TBV_SCALE)

    tb_align = bpy.data.objects.new("TBVector_Slicing_Origin", None)
    tb_align.empty_display_type = 'PLAIN_AXES'
    tb_align.empty_display_size = 50.0
    col_dev.objects.link(tb_align)
    tb_align.parent = tb_root
    tb_align.location = TBV_SLICING_ALIGN_OFFSET
    tb_align.rotation_euler = (0.0, 0.0, 0.0)
    tb_align.scale = (1.0, 1.0, 1.0)

    tb_obj.parent = tb_align
    tb_obj.location = TBV_ORIG_LOC
    tb_obj.rotation_euler = TBV_ORIG_ROT
    tb_obj.scale = (1.0, 1.0, 1.0)

    bpy.context.view_layer.update()

    # Save exact transform record for Scene 2 swap with TBVector - 3D Slicing.blend
    record_path = os.path.join(OUT_DIR, "tbvector_transform.txt")
    with open(record_path, "w", encoding="utf-8") as f:
        f.write("TBVector Transform Record (for Scene 2 TBVector - 3D Slicing.blend swap)\n")
        f.write("=" * 68 + "\n\n")
        f.write(f"Scale applied: {TBV_SCALE} (1.5x real mm->m scale so device reads clearly on camera)\n")
        f.write(f"World dims at {TBV_SCALE}: ~0.266 m W x 0.449 m D x 0.190 m H\n\n")
        f.write("Note on 90 deg X rotation:\n")
        f.write("  In TBVector.blend, 'TBVector V2.2 with Suction Cup' has rot=(+90 deg, 0, 0),\n")
        f.write("  which IS the upright wall/glass-mounted orientation matching TBVector - 3D Slicing.blend\n")
        f.write("  and the reference images (cylinder vertical along Z, suction cup at back, front module facing out).\n\n")
        f.write("Hierarchy in master.blend:\n")
        f.write(f"  1) TBVector_Root:\n")
        f.write(f"       location       = {tuple(round(v, 6) for v in tb_root.location)}\n")
        f.write(f"       rotation_euler = {tuple(round(v, 6) for v in tb_root.rotation_euler)}  (deg: {tuple(round(math.degrees(v), 2) for v in tb_root.rotation_euler)})\n")
        f.write(f"       scale          = {tuple(round(v, 6) for v in tb_root.scale)}\n")
        f.write(f"  2) TBVector_Slicing_Origin (child of TBVector_Root):\n")
        f.write(f"       location       = {tuple(round(v, 6) for v in tb_align.location)}\n")
        f.write(f"       rotation_euler = (0.0, 0.0, 0.0)\n")
        f.write(f"       scale          = (1.0, 1.0, 1.0)\n")
        f.write(f"  3) TBVector V2.2 with Suction Cup (child of TBVector_Slicing_Origin):\n")
        f.write(f"       location       = {tuple(round(v, 6) for v in tb_obj.location)}\n")
        f.write(f"       rotation_euler = {tuple(round(v, 6) for v in tb_obj.rotation_euler)}\n")
        f.write(f"       scale          = {tuple(round(v, 6) for v in tb_obj.scale)}\n\n")
        f.write("How to swap in Scene 2:\n")
        f.write("  1. Append the pre-split/sliced objects from 'TBVector - 3D Slicing.blend'\n")
        f.write("     (05 | ..., 06 | ..., 07 | ..., 08 | ..., Bodi utama, Papan Raspberry Pi, Rangkaian elektronik bawah)\n")
        f.write("     into collection 'Scene2_Explainer'.\n")
        f.write("  2. Parent them to 'TBVector_Slicing_Origin' keeping their original .blend locations/rotations\n")
        f.write("     (Parent -> Object (Keep Transform) OFF, i.e., obj.parent = TBVector_Slicing_Origin).\n")
        f.write("  3. Hide or key visibility off on 'TBVector V2.2 with Suction Cup' at the Scene 2 cut.\n")

    return tb_root, tb_obj


def setup_detection_effect(col_dev, tb_root):
    """Animate device LED/panel green->red, 'Cough detected' 3D text, and expanding cough rings."""
    # 1. Material animation: '0,255,0' (internal LED) and '13,38,62' (front display panel)
    green_rgba = (0.02, 0.85, 0.18, 1.0)
    red_rgba = (0.92, 0.015, 0.015, 1.0)

    def animate_status_material(mat_name, base_idle, emit_idle, emit_active, change_base=True):
        mat = bpy.data.materials.get(mat_name)
        if not mat or not mat.node_tree:
            return
        bsdf = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if not bsdf:
            return
        bc_in = bsdf.inputs["Base Color"]
        ec_in = bsdf.inputs["Emission Color"]
        es_in = bsdf.inputs["Emission Strength"]

        # Idle (Green) at frames 1..COUGH_DETECT_FRAME-1
        for fr in [1, COUGH_DETECT_FRAME - 1]:
            if change_base:
                bc_in.default_value = base_idle
                bc_in.keyframe_insert(data_path="default_value", frame=fr)
            ec_in.default_value = green_rgba
            ec_in.keyframe_insert(data_path="default_value", frame=fr)
            es_in.default_value = emit_idle
            es_in.keyframe_insert(data_path="default_value", frame=fr)

        # Detected (Red) from COUGH_DETECT_FRAME+2 onward
        for fr in [COUGH_DETECT_FRAME + 2, SCENE_END]:
            if change_base:
                bc_in.default_value = red_rgba
                bc_in.keyframe_insert(data_path="default_value", frame=fr)
            ec_in.default_value = red_rgba
            ec_in.keyframe_insert(data_path="default_value", frame=fr)
            es_in.default_value = emit_active
            es_in.keyframe_insert(data_path="default_value", frame=fr)

    animate_status_material("0,255,0", green_rgba, 3.0, 6.0, change_base=True)
    animate_status_material("13,38,62", (0.01, 0.08, 0.04, 1.0), 1.4, 3.2, change_base=True)

    # Small status point light right in front of the TBVector display panel
    led_ldata = bpy.data.lights.new("TBVector_Status_Light", type='POINT')
    led_ldata.shadow_soft_size = 0.04
    led_light = bpy.data.objects.new("TBVector_Status_Light", led_ldata)
    col_dev.objects.link(led_light)
    led_light.parent = tb_root
    led_light.location = (14.5, -315.0, -25.0)
    led_ldata.color = (0.05, 1.0, 0.25)
    led_ldata.energy = 0.25
    led_ldata.keyframe_insert(data_path="color", frame=COUGH_DETECT_FRAME - 1)
    led_ldata.keyframe_insert(data_path="energy", frame=COUGH_DETECT_FRAME - 1)
    led_ldata.color = (1.0, 0.03, 0.02)
    led_ldata.energy = 2.5
    led_ldata.keyframe_insert(data_path="color", frame=COUGH_DETECT_FRAME + 2)
    led_ldata.keyframe_insert(data_path="energy", frame=COUGH_DETECT_FRAME + 2)

    # 2. "Cough detected" 3D Text + crimson badge shifted screen-left (-Y) and up (+Z) above the suction cup,
    # staying cleanly on the camera side of the glass and clear of the man's head across all frames 165-240
    bpy.context.view_layer.update()
    dev_front_pos = tb_root.matrix_world @ Vector((0.0, -310.0, -25.0))
    text_anchor = bpy.data.objects.new("Cough_Detected_Anchor", None)
    col_dev.objects.link(text_anchor)
    text_anchor.location = Vector((-0.48, -0.82, 1.92))
    cam2_pos = Vector((1.45, -0.40, 1.62))
    dir_to_cam = (cam2_pos - text_anchor.location).normalized()
    text_anchor.rotation_euler = dir_to_cam.to_track_quat('Z', 'Y').to_euler()

    bpy.ops.object.text_add(location=(0, 0, 0))
    txt = bpy.context.active_object
    txt.name = "Text_Cough_Detected"
    txt.data.body = "Cough detected"
    txt.data.align_x = 'CENTER'
    txt.data.align_y = 'CENTER'
    txt.data.size = 0.068
    txt.data.extrude = 0.006
    mat_txt = make_principled_mat("Mat_Cough_Text", (1.0, 1.0, 1.0), roughness=0.3, emit_color=(1.0, 1.0, 1.0), emit_strength=1.5)
    txt.data.materials.append(mat_txt)
    move_to_collection(txt, col_dev)
    txt.parent = text_anchor
    txt.location = (0.0, 0.0, 0.012)

    # Deep red pill backdrop behind white text so it reads sharply
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    badge = bpy.context.active_object
    badge.name = "Cough_Detected_Badge"
    badge.scale = (0.58, 0.125, 0.014)
    bpy.ops.object.transform_apply(scale=True)
    mat_badge = make_principled_mat("Mat_Cough_Badge", (0.72, 0.02, 0.02), roughness=0.35, emit_color=(0.75, 0.02, 0.02), emit_strength=0.6)
    badge.data.materials.append(mat_badge)
    move_to_collection(badge, col_dev)
    badge.parent = text_anchor
    badge.location = (0.0, 0.0, 0.0)

    # Animate scale pop-in on text_anchor at COUGH_DETECT_FRAME
    text_anchor.scale = (0.0001, 0.0001, 0.0001)
    text_anchor.keyframe_insert(data_path="scale", frame=1)
    text_anchor.keyframe_insert(data_path="scale", frame=COUGH_DETECT_FRAME - 1)
    text_anchor.scale = (1.08, 1.08, 1.08)
    text_anchor.keyframe_insert(data_path="scale", frame=COUGH_DETECT_FRAME + 4)
    text_anchor.scale = (1.0, 1.0, 1.0)
    text_anchor.keyframe_insert(data_path="scale", frame=COUGH_DETECT_FRAME + 8)

    # 3. Optional expanding acoustic rings from man's mouth toward TBVector
    mouth_pos = Vector((0.0, -0.10, 1.66))
    ring_dir = (dev_front_pos - mouth_pos).normalized()
    ring_rot = ring_dir.to_track_quat('Z', 'Y').to_euler()

    mat_ring = make_principled_mat(
        "Mat_Cough_Wave",
        (1.0, 0.35, 0.25),
        roughness=0.2,
        alpha=0.55,
        emit_color=(1.0, 0.30, 0.20),
        emit_strength=3.5,
    )

    for idx, f0 in enumerate([161, 165, 169]):
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.14,
            minor_radius=0.008,
            major_segments=24,
            minor_segments=8,
            location=mouth_pos,
            rotation=ring_rot,
        )
        ring = bpy.context.active_object
        ring.name = f"Cough_Wave_Ring_{idx+1}"
        ring.data.materials.append(mat_ring)
        move_to_collection(ring, col_dev)

        ring.scale = (0.0001, 0.0001, 0.0001)
        ring.location = mouth_pos
        ring.keyframe_insert(data_path="scale", frame=1)
        ring.keyframe_insert(data_path="scale", frame=f0 - 1)
        ring.keyframe_insert(data_path="location", frame=f0 - 1)

        ring.scale = (0.35, 0.35, 0.35)
        ring.location = mouth_pos.lerp(dev_front_pos, 0.12)
        ring.keyframe_insert(data_path="scale", frame=f0 + 1)
        ring.keyframe_insert(data_path="location", frame=f0 + 1)

        ring.scale = (1.35, 1.35, 1.35)
        ring.location = mouth_pos.lerp(dev_front_pos, 0.88)
        ring.keyframe_insert(data_path="scale", frame=f0 + 12)
        ring.keyframe_insert(data_path="location", frame=f0 + 12)

        ring.scale = (0.0001, 0.0001, 0.0001)
        ring.keyframe_insert(data_path="scale", frame=f0 + 14)


def setup_lighting_and_world(col_env):
    """Set light grey world, ceiling area lights, soft window area light, and sun light."""
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'

    world = bpy.data.worlds.new("Clinic_World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.58, 0.60, 0.63, 1.0)
        bg.inputs["Strength"].default_value = 0.65

    def add_area(name, loc, rot_deg, energy, size, size_y=None, color=(1.0, 0.98, 0.95)):
        ldata = bpy.data.lights.new(name, type='AREA')
        ldata.energy = energy
        ldata.color = color
        if size_y is not None:
            ldata.shape = 'RECTANGLE'
            ldata.size = size
            ldata.size_y = size_y
        else:
            ldata.shape = 'SQUARE'
            ldata.size = size
        lobj = bpy.data.objects.new(name, ldata)
        col_env.objects.link(lobj)
        lobj.location = loc
        lobj.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        return lobj

    # Ceiling area lights
    add_area("Light_Ceiling_Front", (0.0, 0.2, 2.88), (0, 0, 0), energy=85.0, size=1.4, color=(1.0, 0.98, 0.95))
    add_area("Light_Ceiling_Back", (0.0, 3.6, 2.88), (0, 0, 0), energy=80.0, size=1.4, color=(1.0, 0.98, 0.95))
    # Soft hallway ceiling area light so corridor behind doorway has no dark void
    add_area("Light_Hallway", (0.10, 8.6, 2.75), (0, 0, 0), energy=65.0, size=1.2, size_y=2.4, color=(0.98, 0.97, 0.94))

    # Soft window area light pointing +X into room (after -90 deg Y rot, local X=size is vertical Z, local Y=size_y is horizontal Y)
    add_area("Light_Window_Soft", (-3.05, 2.4, 1.70), (0, -90, 0), energy=160.0, size=1.3, size_y=3.6, color=(0.90, 0.95, 1.0))

    # Sun light shining through the left window gap into the clinic
    sdata = bpy.data.lights.new("Light_Sun_Window", type='SUN')
    sdata.energy = 2.4
    sdata.color = (1.0, 0.96, 0.88)
    sdata.angle = math.radians(3.0)
    sobj = bpy.data.objects.new("Light_Sun_Window", sdata)
    col_env.objects.link(sobj)
    sobj.location = (-5.0, 2.4, 3.8)
    # Aim from (-5, 2.4, 3.8) toward (+0.5, 0.5, 0.5)
    sun_dir = (Vector((0.5, 0.5, 0.5)) - sobj.location).normalized()
    sobj.rotation_euler = sun_dir.to_track_quat('-Z', 'Y').to_euler()


def setup_cameras(col_env):
    """Create Camera_1_Wide and Camera_2_Cough bound to timeline markers."""
    scene = bpy.context.scene

    def add_cam(name, loc, target, lens=35.0):
        cdata = bpy.data.cameras.new(name)
        cdata.lens = lens
        cdata.clip_start = 0.05
        cdata.clip_end = 100.0
        cobj = bpy.data.objects.new(name, cdata)
        col_env.objects.link(cobj)
        cobj.location = loc
        direction = (Vector(target) - Vector(loc)).normalized()
        cobj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        return cobj

    # Camera 1: Wide shot establishing room, TBVector unobstructed, doorway+hallway, and man walking in larger in frame
    cam1 = add_cam("Camera_1_Wide", loc=(2.15, -1.75, 1.85), target=(-0.58, 1.45, 1.06), lens=24.0)

    # Camera 2: Closer shot of the cough with TBVector in frame (unchanged)
    cam2 = add_cam("Camera_2_Cough", loc=(1.45, -0.40, 1.62), target=(-0.30, -0.36, 1.56), lens=35.0)

    # Bind cameras to timeline markers
    m1 = scene.timeline_markers.new("Cam1_Wide", frame=1)
    m1.camera = cam1

    m2 = scene.timeline_markers.new("Cam2_Cough", frame=130)
    m2.camera = cam2

    scene.camera = cam1
    return cam1, cam2


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)

    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start = SCENE_START
    scene.frame_end = SCENE_END

    # Required collections
    col_char = make_collection("Character")
    col_dev = make_collection("Device")
    col_env = make_collection("Environment_Scene1")
    make_collection("Scene2_Explainer")  # Empty placeholder for Scene 2

    # 1. Append master character (CoughRig + dude.002 + Batuk) from lowpoly_dude_batuk.blend
    with bpy.data.libraries.load(os.path.join(BASE, "lowpoly_dude_batuk.blend"), link=False) as (df, dt):
        dt.objects = ["CoughRig", "dude.002"]
        dt.actions = ["Batuk"]
    for obj in dt.objects:
        col_char.objects.link(obj)
    crig = bpy.data.objects["CoughRig"]
    dude = bpy.data.objects["dude.002"]
    act_batuk = bpy.data.actions["Batuk"]
    act_batuk.use_fake_user = True

    # 2. Retarget Walk onto CoughRig
    act_walk, cycle_dist, speed_pf = retarget_walk_onto_coughrig(crig)
    start_y, speed_pf = setup_character_nla_and_path(crig, act_walk, act_batuk, speed_pf)

    # 3. Build clinic waiting room
    wing_center, wing_rot_z = build_environment(col_env)

    # 4. Append & mount TBVector on the angled reception glass wing at head height
    # Offset slightly toward the man along the wing's front normal (+Y rotated by wing_rot_z) so suction cup touches glass
    wing_normal = Euler((0, 0, wing_rot_z), 'XYZ').to_matrix() @ Vector((0, 1, 0))
    mount_pos = Vector((wing_center.x, wing_center.y, 1.58)) + wing_normal * 0.012
    tb_root, _ = setup_device(col_dev, mount_pos, wing_rot_z)

    # 5. Lighting, world & cough detection effect
    setup_lighting_and_world(col_env)
    setup_detection_effect(col_dev, tb_root)

    # 6. Cameras bound to timeline markers
    cam1, cam2 = setup_cameras(col_env)

    # 7. Final render settings (1920x1080, 24 fps, FFmpeg MP4 H.264) - DO NOT render full video yet
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = 'VIDEO'
    scene.render.image_settings.file_format = 'FFMPEG'
    scene.render.ffmpeg.format = 'MPEG4'
    scene.render.ffmpeg.codec = 'H264'
    scene.render.ffmpeg.constant_rate_factor = 'MEDIUM'
    scene.render.filepath = os.path.join(OUT_DIR, "tbvector_scene1.mp4")

    master_blend = os.path.join(OUT_DIR, "master.blend")
    bpy.ops.wm.save_as_mainfile(filepath=master_blend)
    print(f"Saved {master_blend}")
    print(f"Walk speed: {speed_pf:.6f} m/frame ({speed_pf * FPS:.4f} m/s), cycle distance: {cycle_dist:.4f} m, start_y: {start_y:.4f} m")

    # 8. Render 960x540 PNG preview stills (without overwriting master.blend output settings)
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = 'IMAGE'
    scene.render.image_settings.file_format = 'PNG'

    previews = [
        (1, cam1, "preview_cam1_f001.png"),
        (40, cam1, "preview_cam1_f040.png"),
        (75, cam1, "preview_cam1_f075.png"),
        (125, cam1, "preview_cam1_f125.png"),
        (156, cam2, "preview_cam2_f156.png"),
        (170, cam2, "preview_cam2_f170.png"),
        (185, cam2, "preview_cam2_f185.png"),
    ]
    for frame, cam, fname in previews:
        scene.frame_set(frame)
        scene.camera = cam
        scene.render.filepath = os.path.join(OUT_DIR, fname)
        bpy.ops.render.render(write_still=True)

    print("All preview stills rendered.")


if __name__ == "__main__":
    main()
