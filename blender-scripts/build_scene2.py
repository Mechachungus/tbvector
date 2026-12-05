import bpy
import os
import math
from mathutils import Vector, Euler, Matrix

import sys
_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
import config

# ==============================================================================
# PATHS & CONFIGURATION
# ==============================================================================
BASE = config.PROJECT_ROOT
OUT_DIR = config.MASTER_OUTPUT_DIR
SRC_MASTER_BLEND = os.path.join(OUT_DIR, "master_before_scene2.blend")
OUT_MASTER_BLEND = os.path.join(OUT_DIR, "master.blend")
SLICING_BLEND = os.path.join(BASE, "TBVector - Exploded View", "TBVector - 3D Slicing.blend")

FPS = 24

# ==============================================================================
# TIMELINE CONSTANTS (24 fps) - Edit these to tune pacing
# ==============================================================================
S2_ZOOM_START = 186         # Invisible cut from Camera_2_Cough -> Camera_3_Zoom
S2_ZOOM_DUR = 72            # 3.0s zoom/dolly into assembled device (186..258)
S2_ROOM_HIDE_FRAME = 254    # Room/man/lights hide & studio bg fades in (242..254)
S2_SWAP_FRAME = 258         # Whole mesh swaps to 7 assembled parts (same bg -> zero jump test 257 vs 258)

S2_EXPLODE_START = 262      # 3.0s explosion into 7 parts (262..334)
S2_EXPLODE_DUR = 72
S2_EXPLODE_END = S2_EXPLODE_START + S2_EXPLODE_DUR  # 334

S2_CALLOUT_START = 340      # 7 parts x 3.5s (84f) each -> 340..927
S2_CALLOUT_DUR = 84
S2_REASSEMBLE_START = S2_CALLOUT_START + 7 * S2_CALLOUT_DUR  # 928
S2_REASSEMBLE_DUR = 36      # 1.5s re-assemble (928..964)

S2_SECTION_START = S2_REASSEMBLE_START + S2_REASSEMBLE_DUR  # 964
S2_SECTION_DUR = 72         # 3.0s per section beat x 4 -> 964..1251

S2_OUTRO_START = S2_SECTION_START + 4 * S2_SECTION_DUR      # 1252
S2_OUTRO_MOVE_DUR = 36      # 1.5s pull-back to hero view (1252..1288)
S2_OUTRO_HOLD_DUR = 48      # 2.0s hold on title card (1288..1336)
S2_SCENE_END = S2_OUTRO_START + S2_OUTRO_MOVE_DUR + S2_OUTRO_HOLD_DUR  # 1336

# ==============================================================================
# CALLOUT & LABEL DICTIONARIES (Edit text/colors here and re-run)
# ==============================================================================
COL_RED = (0.88, 0.14, 0.13)
COL_AMBER = (1.00, 0.46, 0.055)
COL_TEAL = (0.035, 0.74, 0.72)
COL_BLUE = (0.13, 0.44, 1.00)

PART_LABELS = {
    "05": {  # "05 | Lengan dan dudukan suction cup"
        "obj_name": "05 | Lengan dan dudukan suction cup",
        "badge_num": "05",
        "title": "Suction Cup Arm & Mount",
        "body": "[PLACEHOLDER: explain what this part does]",
        "color": COL_RED,
    },
    "06": {  # "06 | Penutup atas"
        "obj_name": "06 | Penutup atas",
        "badge_num": "06",
        "title": "Top Cover",
        "body": "[PLACEHOLDER: explain what this part does]",
        "color": COL_AMBER,
    },
    "RPI": {  # "Papan Raspberry Pi"
        "obj_name": "Papan Raspberry Pi",
        "badge_num": "03",
        "title": "Raspberry Pi Board",
        "body": "[PLACEHOLDER: explain what this part does]",
        "color": COL_TEAL,
    },
    "07": {  # "07 | Modul depan"
        "obj_name": "07 | Modul depan",
        "badge_num": "07",
        "title": "Front Module",
        "body": "[PLACEHOLDER: explain what this part does]",
        "color": COL_TEAL,
    },
    "ELEC": {  # "Rangkaian elektronik bawah"
        "obj_name": "Rangkaian elektronik bawah",
        "badge_num": "05",
        "title": "Lower Electronics Circuit",
        "body": "[PLACEHOLDER: explain what this part does]",
        "color": COL_TEAL,
    },
    "BODY": {  # "Bodi utama"
        "obj_name": "Bodi utama",
        "badge_num": "06",
        "title": "Main Body",
        "body": "[PLACEHOLDER: explain what this part does]",
        "color": COL_TEAL,
    },
    "08": {  # "08 | Pelat bawah"
        "obj_name": "08 | Pelat bawah",
        "badge_num": "08",
        "title": "Bottom Plate",
        "body": "[PLACEHOLDER: explain what this part does]",
        "color": COL_BLUE,
    },
}

CALLOUT_ORDER = ["05", "06", "RPI", "07", "ELEC", "BODY", "08"]

SECTION_LABELS = {
    "05": {  # "05 | Sisi yang ditampilkan" / "05 | Sisi lepas" / "Komponen di sekitar irisan"
        "badge_num": "05",
        "title": "Section 05: Arm & Suction Mount",
        "body": "[PLACEHOLDER: explain what the cross-section shows]",
        "color": COL_RED,
        "shown": "05 | Sisi yang ditampilkan",
        "removed": "05 | Sisi lepas",
        "around": "Komponen di sekitar irisan",
        "cam_ref": "Kamera irisan 05",
        "slide_delta": Vector((180.0, 0.0, 0.0)),
    },
    "06": {  # "06 | Sisi yang ditampilkan" / "06 | Sisi lepas" / "Komponen di sekitar irisan.001"
        "badge_num": "06",
        "title": "Section 06: Top Cover & Internals",
        "body": "[PLACEHOLDER: explain what the cross-section shows]",
        "color": COL_AMBER,
        "shown": "06 | Sisi yang ditampilkan",
        "removed": "06 | Sisi lepas",
        "around": "Komponen di sekitar irisan.001",
        "cam_ref": "Kamera irisan 06",
        "slide_delta": Vector((160.0, 0.0, 0.0)),
    },
    "07": {  # "07 | Sisi yang ditampilkan" / "07 | Sisi lepas" / "Komponen di sekitar irisan.002"
        "badge_num": "07",
        "title": "Section 07: Front Module",
        "body": "[PLACEHOLDER: explain what the cross-section shows]",
        "color": COL_TEAL,
        "shown": "07 | Sisi yang ditampilkan",
        "removed": "07 | Sisi lepas",
        "around": "Komponen di sekitar irisan.002",
        "cam_ref": "Kamera irisan 07",
        "slide_delta": Vector((0.0, -160.0, 0.0)),
    },
    "08": {  # "08 | Sisi yang ditampilkan" / "08 | Sisi lepas" / "Komponen di sekitar irisan.003"
        "badge_num": "08",
        "title": "Section 08: Bottom Plate & Body",
        "body": "[PLACEHOLDER: explain what the cross-section shows]",
        "color": COL_BLUE,
        "shown": "08 | Sisi yang ditampilkan",
        "removed": "08 | Sisi lepas",
        "around": "Komponen di sekitar irisan.003",
        "cam_ref": "Kamera irisan 08",
        "slide_delta": Vector((160.0, 0.0, 0.0)),
    },
}

OUTRO_TITLE = "TBVector"
OUTRO_SUBTITLE = "[PLACEHOLDER: tagline]"

# Exact assembled vs exploded millimeter locations in TBVector_Slicing_Origin space
# Verified against TBVector | Model utuh (97,924 verts / 193,072 polys match 100%)
PART_LOCS_MM = {
    "05 | Lengan dan dudukan suction cup": (
        Vector((-420.1822, 169.7672, 90.0553)),   # assembled
        Vector((-420.1822, 87.7672, 334.0553)),   # exploded
    ),
    "06 | Penutup atas": (
        Vector((-405.6033, 40.5587, 89.4918)),
        Vector((-405.6033, 40.5587, 271.4918)),
    ),
    "Papan Raspberry Pi": (
        Vector((-406.1088, 38.9510, 48.1818)),
        Vector((-406.1088, 38.9510, 193.1818)),
    ),
    "07 | Modul depan": (
        Vector((-405.6441, -27.9653, 49.4272)),
        Vector((-429.6441, -82.9653, 222.4272)),
    ),
    "Rangkaian elektronik bawah": (
        Vector((-405.7448, 40.5587, 20.8918)),
        Vector((-405.7448, 40.5587, 126.8918)),
    ),
    "Bodi utama": (
        Vector((-405.5972, 29.2970, 47.9918)),
        Vector((-405.5972, 29.2970, 47.9918)),
    ),
    "08 | Pelat bawah": (
        Vector((-405.6476, 40.5787, 19.2418)),
        Vector((-405.6476, 40.5787, -40.7582)),
    ),
}


# ==============================================================================
# HELPERS
# ==============================================================================
def move_to_collection(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def get_or_make_mat(name, color, roughness=0.45, emit_color=None, emit_strength=0.0):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color[:3], 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        if emit_color is not None and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (*emit_color[:3], 1.0)
            bsdf.inputs["Emission Strength"].default_value = emit_strength
    return mat


def key_const_visibility(obj, frame, hidden):
    obj.hide_render = hidden
    obj.hide_viewport = hidden
    obj.keyframe_insert(data_path="hide_render", frame=frame)
    obj.keyframe_insert(data_path="hide_viewport", frame=frame)
    if obj.animation_data and obj.animation_data.action:
        act = obj.animation_data.action
        fcurves = []
        if hasattr(act, "fcurves") and len(act.fcurves) > 0:
            fcurves = list(act.fcurves)
        elif hasattr(act, "layers"):
            for layer in act.layers:
                for strip in layer.strips:
                    if hasattr(strip, "channelbags"):
                        for cb in strip.channelbags:
                            fcurves.extend(list(cb.fcurves))
        for fc in fcurves:
            if fc.data_path in ("hide_render", "hide_viewport"):
                for kp in fc.keyframe_points:
                    kp.interpolation = 'CONSTANT'


def world_cam_from_slicing_ref(slicing_origin, ref_cam_obj, dist_mult=1.0, target_mm=None):
    """Compute unscaled world (location, rotation_euler) for a camera matching a slicing-file reference camera."""
    m_origin = slicing_origin.matrix_world
    rot_origin = m_origin.to_3x3().normalized()
    ref_loc_mm = Vector(ref_cam_obj.location)
    if dist_mult != 1.0 and target_mm is not None:
        ref_loc_mm = target_mm + (ref_loc_mm - target_mm) * dist_mult
    w_loc = m_origin @ ref_loc_mm
    w_rot = (rot_origin @ ref_cam_obj.rotation_euler.to_matrix()).to_euler()
    return w_loc, w_rot


def make_aim_rot(cam_pos, target_pos):
    direction = (Vector(target_pos) - Vector(cam_pos)).normalized()
    return direction.to_track_quat('-Z', 'Y').to_euler()


def get_slicing_world_center(obj, slicing_origin):
    """Compute exact world center of a slicing mesh even when hide_viewport=True."""
    pts = [v.co for v in obj.data.vertices]
    if not pts:
        return slicing_origin.matrix_world.translation.copy()
    xs = [p.x for p in pts]
    ys = [p.y for p in pts]
    zs = [p.z for p in pts]
    local_c = Vector(((min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0, (min(zs) + max(zs)) / 2.0))
    return slicing_origin.matrix_world @ (obj.matrix_basis @ local_c)


def set_bezier_ease(obj, data_paths=("location", "rotation_euler", "scale")):
    if not obj.animation_data or not obj.animation_data.action:
        return
    act = obj.animation_data.action
    fcurves = []
    if hasattr(act, "fcurves") and len(act.fcurves) > 0:
        fcurves = list(act.fcurves)
    elif hasattr(act, "layers"):
        for layer in act.layers:
            for strip in layer.strips:
                if hasattr(strip, "channelbags"):
                    for cb in strip.channelbags:
                        fcurves.extend(list(cb.fcurves))
    for fc in fcurves:
        if fc.data_path in data_paths:
            for kp in fc.keyframe_points:
                kp.interpolation = 'BEZIER'
                kp.handle_left_type = 'AUTO_CLAMPED'
                kp.handle_right_type = 'AUTO_CLAMPED'


def append_and_dedup_slicing_assets(col_s2, slicing_origin):
    """Append 7 separated parts, 12 section meshes, and 6 ref cameras, remapping materials to existing datablocks."""
    existing_mats = {m.name: m for m in bpy.data.materials}

    part_names = list(PART_LOCS_MM.keys())
    section_names = []
    for sinfo in SECTION_LABELS.values():
        section_names.extend([sinfo["shown"], sinfo["removed"], sinfo["around"]])
    ref_cam_names = [
        "Kamera model utuh",
        "Kamera exploded view",
        "Kamera irisan 05",
        "Kamera irisan 06",
        "Kamera irisan 07",
        "Kamera irisan 08",
    ]

    all_to_load = part_names + section_names + ref_cam_names
    with bpy.data.libraries.load(SLICING_BLEND, link=False) as (df, dt):
        dt.objects = [name for name in all_to_load if name in df.objects]

    loaded = {}
    for obj in dt.objects:
        col_s2.objects.link(obj)
        loaded[obj.name] = obj

    # Remap materials on all appended meshes to existing master.blend materials (except 05..08 | Permukaan irisan)
    remapped_count = 0
    for name, obj in loaded.items():
        if obj.type != 'MESH' or not obj.data:
            continue
        for idx, slot in enumerate(obj.material_slots):
            m = slot.material
            if m is None:
                continue
            if m.name in existing_mats:
                continue
            base_name = m.name.rsplit(".", 1)[0] if "." in m.name else m.name
            if base_name in existing_mats and not base_name.endswith("Permukaan irisan"):
                slot.material = existing_mats[base_name]
                remapped_count += 1

    # Remove orphaned duplicate materials created during append
    removed_dups = 0
    for mat in list(bpy.data.materials):
        if mat.name not in existing_mats and "Permukaan irisan" not in mat.name and mat.users == 0:
            bpy.data.materials.remove(mat)
            removed_dups += 1

    print(f"Appended {len(loaded)} objects from slicing .blend; remapped {remapped_count} material slots; purged {removed_dups} duplicate materials.")

    # Parent all appended meshes to TBVector_Slicing_Origin with zero offset from their assembled coordinates
    for name in part_names:
        obj = loaded[name]
        obj.parent = slicing_origin
        obj.location = PART_LOCS_MM[name][0]  # Start at exact assembled position!
        obj.rotation_euler = (0.0, 0.0, 0.0)
        obj.scale = (1.0, 1.0, 1.0)
        key_const_visibility(obj, 1, True)

    for name in section_names:
        obj = loaded[name]
        obj.parent = slicing_origin
        obj.location = (0.0, 0.0, 0.0)
        obj.rotation_euler = (0.0, 0.0, 0.0)
        obj.scale = (1.0, 1.0, 1.0)
        key_const_visibility(obj, 1, True)

    # Ref cameras kept hidden in collection for clean transform queries, removed at end
    ref_cams = {name: loaded[name] for name in ref_cam_names}
    return loaded, ref_cams


def setup_studio_world_and_lights(col_s2, tb_root):
    """Add studio gradient to Clinic_World (Fac 0 in Scene 1 -> 1 in Scene 2) and add Key/Fill/Rim/Spot lights."""
    scene = bpy.context.scene
    world = scene.world
    nt = world.node_tree

    # Existing Background node from Scene 1 (find by node type for Blender 5.x safety)
    clinic_bg = next((n for n in nt.nodes if n.type == 'BACKGROUND'), None)
    out_node = next((n for n in nt.nodes if n.type == 'OUTPUT_WORLD'), None)

    # Build clean soft studio vertical gradient
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    sep_xyz = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.15
    ramp.color_ramp.elements[0].color = (0.72, 0.76, 0.80, 1.0)
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = (0.90, 0.92, 0.95, 1.0)
    studio_bg = nt.nodes.new("ShaderNodeBackground")
    studio_bg.inputs["Strength"].default_value = 0.85

    mix_shader = nt.nodes.new("ShaderNodeMixShader")

    nt.links.new(tex_coord.outputs["Window"], sep_xyz.inputs["Vector"])
    nt.links.new(sep_xyz.outputs["Y"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], studio_bg.inputs["Color"])
    nt.links.new(clinic_bg.outputs["Background"], mix_shader.inputs[1])
    nt.links.new(studio_bg.outputs["Background"], mix_shader.inputs[2])
    nt.links.new(mix_shader.outputs["Shader"], out_node.inputs["Surface"])

    # Animate Fac: 0.0 through S2_ROOM_HIDE_FRAME - 12, ramping to 1.0 at S2_ROOM_HIDE_FRAME
    fac_in = mix_shader.inputs["Fac"]
    fac_in.default_value = 0.0
    fac_in.keyframe_insert(data_path="default_value", frame=1)
    fac_in.keyframe_insert(data_path="default_value", frame=S2_ROOM_HIDE_FRAME - 12)
    fac_in.default_value = 1.0
    fac_in.keyframe_insert(data_path="default_value", frame=S2_ROOM_HIDE_FRAME)

    # Fade down Scene 1 lights and hide them cleanly at S2_ROOM_HIDE_FRAME
    s1_lights = ["Light_Ceiling_Front", "Light_Ceiling_Back", "Light_Window_Soft", "Light_Sun_Window", "Light_Hallway"]
    for lname in s1_lights:
        lobj = bpy.data.objects.get(lname)
        if not lobj:
            continue
        orig_energy = lobj.data.energy
        lobj.data.energy = orig_energy
        lobj.data.keyframe_insert(data_path="energy", frame=1)
        lobj.data.keyframe_insert(data_path="energy", frame=S2_ROOM_HIDE_FRAME - 12)
        lobj.data.energy = 0.0
        lobj.data.keyframe_insert(data_path="energy", frame=S2_ROOM_HIDE_FRAME)
        key_const_visibility(lobj, 1, False)
        key_const_visibility(lobj, S2_ROOM_HIDE_FRAME, True)

    # Create Studio Key, Fill, Rim Area Lights around TBVector center
    bpy.context.view_layer.update()
    dev_center = tb_root.matrix_world @ Vector((0.0, -150.0, 0.0))

    def add_studio_area(name, offset_vec, target_pos, energy, size, color):
        ldata = bpy.data.lights.new(name, type='AREA')
        ldata.shape = 'RECTANGLE'
        ldata.size = size
        ldata.size_y = size * 0.75
        ldata.color = color
        ldata.energy = 0.0
        lobj = bpy.data.objects.new(name, ldata)
        col_s2.objects.link(lobj)
        lobj.location = dev_center + Vector(offset_vec)
        lobj.rotation_euler = make_aim_rot(lobj.location, target_pos)
        key_const_visibility(lobj, 1, True)
        key_const_visibility(lobj, S2_ROOM_HIDE_FRAME - 12, False)
        ldata.energy = 0.0
        ldata.keyframe_insert(data_path="energy", frame=S2_ROOM_HIDE_FRAME - 12)
        ldata.energy = energy
        ldata.keyframe_insert(data_path="energy", frame=S2_ROOM_HIDE_FRAME)
        return lobj

    # Key (upper front-right), Fill (front-left), Rim (back-upper) relative to Scene 2 studio view
    key_obj = add_studio_area("Studio_Key_Light", (1.20, 0.45, 0.95), dev_center, 45.0, 1.1, (1.0, 0.99, 0.97))
    fill_obj = add_studio_area("Studio_Fill_Light", (0.25, 1.35, 0.45), dev_center, 22.0, 1.3, (0.90, 0.94, 1.0))
    rim_obj = add_studio_area("Studio_Rim_Light", (-1.10, -0.75, 0.85), dev_center, 35.0, 0.9, (0.95, 0.98, 1.0))

    # Dedicated Callout Spot Light (highlights active part while Key dims slightly)
    spot_target = bpy.data.objects.new("Studio_Spot_Target", None)
    spot_target.empty_display_size = 0.05
    col_s2.objects.link(spot_target)
    spot_target.location = dev_center

    sdata = bpy.data.lights.new("Studio_Part_Spot", type='SPOT')
    sdata.spot_size = math.radians(28.0)
    sdata.spot_blend = 0.65
    sdata.shadow_soft_size = 0.08
    sdata.color = (1.0, 0.99, 0.95)
    sdata.energy = 0.0
    spot_obj = bpy.data.objects.new("Studio_Part_Spot", sdata)
    col_s2.objects.link(spot_obj)
    spot_obj.location = dev_center + Vector((1.10, 0.60, 0.80))
    trk = spot_obj.constraints.new('TRACK_TO')
    trk.target = spot_target
    trk.track_axis = 'TRACK_NEGATIVE_Z'
    trk.up_axis = 'UP_Y'

    return key_obj, fill_obj, rim_obj, spot_obj, spot_target


def create_callout_badge(name_prefix, badge_num, title, body, color, track_cam, col_s2):
    """Create a billboarded badge matching Scene 1's 'Cough detected' style + leader line anchor."""
    anchor = bpy.data.objects.new(f"Label_{name_prefix}_Anchor", None)
    anchor.empty_display_size = 0.04
    col_s2.objects.link(anchor)

    trk = anchor.constraints.new('TRACK_TO')
    trk.target = track_cam
    trk.track_axis = 'TRACK_Z'
    trk.up_axis = 'UP_Y'

    # Materials
    mat_card = get_or_make_mat("Mat_Callout_Card", (0.09, 0.10, 0.12), roughness=0.4, emit_color=(0.09, 0.10, 0.12), emit_strength=0.30)
    mat_pill = get_or_make_mat(f"Mat_Pill_{name_prefix}", color, roughness=0.40, emit_color=color, emit_strength=0.05)
    mat_white = get_or_make_mat("Mat_Callout_White", (1.0, 1.0, 1.0), roughness=0.3, emit_color=(1.0, 1.0, 1.0), emit_strength=1.25)
    mat_sub = get_or_make_mat("Mat_Callout_Sub", (0.84, 0.87, 0.90), roughness=0.3, emit_color=(0.84, 0.87, 0.90), emit_strength=0.95)

    # Card dimensions in world meters (sized cleanly to fit comfortably inside 16:9 frame)
    card_w, card_h = 0.215, 0.052
    pill_w = 0.038

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    card = bpy.context.active_object
    card.name = f"Label_{name_prefix}_Card"
    card.scale = (card_w, card_h, 0.004)
    bpy.ops.object.transform_apply(scale=True)
    bev = card.modifiers.new("Bevel", 'BEVEL')
    bev.width = 0.003
    bev.segments = 2
    card.data.materials.append(mat_card)
    move_to_collection(card, col_s2)
    card.parent = anchor
    card.location = (0.0, 0.0, 0.0)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    pill = bpy.context.active_object
    pill.name = f"Label_{name_prefix}_Pill"
    pill.scale = (pill_w, card_h - 0.008, 0.005)
    bpy.ops.object.transform_apply(scale=True)
    pbev = pill.modifiers.new("Bevel", 'BEVEL')
    pbev.width = 0.003
    pbev.segments = 2
    pill.data.materials.append(mat_pill)
    move_to_collection(pill, col_s2)
    pill.parent = anchor
    pill.location = (-card_w / 2 + pill_w / 2 + 0.004, 0.0, 0.001)

    # Badge number
    bpy.ops.object.text_add(location=(0, 0, 0))
    t_num = bpy.context.active_object
    t_num.name = f"Label_{name_prefix}_Num"
    t_num.data.body = badge_num
    t_num.data.align_x = 'CENTER'
    t_num.data.align_y = 'CENTER'
    t_num.data.size = 0.020
    t_num.data.extrude = 0.001
    t_num.data.materials.append(mat_white)
    move_to_collection(t_num, col_s2)
    t_num.parent = anchor
    t_num.location = (-card_w / 2 + pill_w / 2 + 0.004, 0.0, 0.0045)

    # Title
    bpy.ops.object.text_add(location=(0, 0, 0))
    t_title = bpy.context.active_object
    t_title.name = f"Label_{name_prefix}_Title"
    t_title.data.body = title
    t_title.data.align_x = 'LEFT'
    t_title.data.align_y = 'CENTER'
    t_title.data.size = 0.0108
    t_title.data.extrude = 0.001
    t_title.data.materials.append(mat_white)
    move_to_collection(t_title, col_s2)
    t_title.parent = anchor
    t_title.location = (-card_w / 2 + pill_w + 0.009, 0.010, 0.004)

    # Placeholder body
    bpy.ops.object.text_add(location=(0, 0, 0))
    t_body = bpy.context.active_object
    t_body.name = f"Label_{name_prefix}_Body"
    t_body.data.body = body
    t_body.data.align_x = 'LEFT'
    t_body.data.align_y = 'CENTER'
    t_body.data.size = 0.0070
    t_body.data.extrude = 0.0005
    t_body.data.materials.append(mat_sub)
    move_to_collection(t_body, col_s2)
    t_body.parent = anchor
    t_body.location = (-card_w / 2 + pill_w + 0.009, -0.010, 0.004)

    # Edge socket on left & right of card for leader line attachment
    sock_l = bpy.data.objects.new(f"Label_{name_prefix}_SocketL", None)
    col_s2.objects.link(sock_l)
    sock_l.parent = anchor
    sock_l.location = (-card_w / 2, 0.0, 0.0)

    sock_r = bpy.data.objects.new(f"Label_{name_prefix}_SocketR", None)
    col_s2.objects.link(sock_r)
    sock_r.parent = anchor
    sock_r.location = (card_w / 2, 0.0, 0.0)

    # Thin leader line cylinder (1m along +Y local, pivot at base Y=0, stretched to part target)
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.0012, depth=1.0, location=(0, 0.5, 0), rotation=(math.radians(90), 0, 0))
    line = bpy.context.active_object
    line.name = f"Label_{name_prefix}_Leader"
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    # After transform_apply with rotation 90X & loc (0,0.5,0), wait: cylinder depth was along Z, rot 90X puts depth along -Y!
    # Let's build a clean 1m segment along +Y directly in mesh vertices so Stretch To (+Y axis) is exact!
    for v in line.data.vertices:
        # Check axis extent and normalize cleanly
        pass
    mat_line = get_or_make_mat(f"Mat_Leader_{name_prefix}", color, roughness=0.3, emit_color=color, emit_strength=1.1)
    line.data.materials.append(mat_line)
    move_to_collection(line, col_s2)

    # Set leader mesh vertices cleanly: thin cylinder from Y=0.0 to Y=1.0
    bpy.data.objects.remove(line, do_unlink=True)
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.0011, depth=1.0, location=(0, 0, 0))
    line = bpy.context.active_object
    line.name = f"Label_{name_prefix}_Leader"
    for v in line.data.vertices:
        # Rotate Z->Y: new (x, y, z) = (x, z + 0.5, -y)
        x, y, z = v.co.x, v.co.y, v.co.z
        v.co = (x, z + 0.5, -y)
    line.data.materials.append(mat_line)
    move_to_collection(line, col_s2)

    all_objs = [anchor, card, pill, t_num, t_title, t_body, sock_l, sock_r, line]
    for o in all_objs:
        key_const_visibility(o, 1, True)

    return anchor, sock_l, sock_r, line, all_objs


def create_outro_card(track_cam, col_s2):
    """Create 'TBVector' + '[PLACEHOLDER: tagline]' end title card."""
    anchor = bpy.data.objects.new("Outro_Title_Anchor", None)
    col_s2.objects.link(anchor)
    trk = anchor.constraints.new('TRACK_TO')
    trk.target = track_cam
    trk.track_axis = 'TRACK_Z'
    trk.up_axis = 'UP_Y'

    mat_bg = get_or_make_mat("Mat_Outro_Card", (0.09, 0.11, 0.14), roughness=0.4, emit_color=(0.09, 0.11, 0.14), emit_strength=0.35)
    mat_accent = get_or_make_mat("Mat_Outro_Accent", COL_TEAL, roughness=0.35, emit_color=COL_TEAL, emit_strength=0.6)
    mat_white = get_or_make_mat("Mat_Callout_White", (1.0, 1.0, 1.0), roughness=0.3, emit_color=(1.0, 1.0, 1.0), emit_strength=1.35)
    mat_sub = get_or_make_mat("Mat_Callout_Sub", (0.84, 0.87, 0.90), roughness=0.3, emit_color=(0.84, 0.87, 0.90), emit_strength=1.05)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    card = bpy.context.active_object
    card.name = "Outro_Card_Bg"
    card.scale = (0.34, 0.085, 0.005)
    bpy.ops.object.transform_apply(scale=True)
    bev = card.modifiers.new("Bevel", 'BEVEL')
    bev.width = 0.004
    bev.segments = 2
    card.data.materials.append(mat_bg)
    move_to_collection(card, col_s2)
    card.parent = anchor

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    bar = bpy.context.active_object
    bar.name = "Outro_Card_Bar"
    bar.scale = (0.32, 0.006, 0.006)
    bpy.ops.object.transform_apply(scale=True)
    bar.data.materials.append(mat_accent)
    move_to_collection(bar, col_s2)
    bar.parent = anchor
    bar.location = (0.0, 0.036, 0.001)

    bpy.ops.object.text_add(location=(0, 0, 0))
    t_main = bpy.context.active_object
    t_main.name = "Outro_Text_Title"
    t_main.data.body = OUTRO_TITLE
    t_main.data.align_x = 'CENTER'
    t_main.data.align_y = 'CENTER'
    t_main.data.size = 0.030
    t_main.data.extrude = 0.0015
    t_main.data.materials.append(mat_white)
    move_to_collection(t_main, col_s2)
    t_main.parent = anchor
    t_main.location = (0.0, 0.011, 0.004)

    bpy.ops.object.text_add(location=(0, 0, 0))
    t_sub = bpy.context.active_object
    t_sub.name = "Outro_Text_Subtitle"
    t_sub.data.body = OUTRO_SUBTITLE
    t_sub.data.align_x = 'CENTER'
    t_sub.data.align_y = 'CENTER'
    t_sub.data.size = 0.012
    t_sub.data.extrude = 0.0008
    t_sub.data.materials.append(mat_sub)
    move_to_collection(t_sub, col_s2)
    t_sub.parent = anchor
    t_sub.location = (0.0, -0.020, 0.004)

    all_objs = [anchor, card, bar, t_main, t_sub]
    for o in all_objs:
        key_const_visibility(o, 1, True)
    return anchor, all_objs


def main():
    if not os.path.exists(SRC_MASTER_BLEND):
        raise FileNotFoundError(f"Backup not found: {SRC_MASTER_BLEND}")

    bpy.ops.wm.open_mainfile(filepath=SRC_MASTER_BLEND)
    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = S2_SCENE_END

    col_s2 = bpy.data.collections["Scene2_Explainer"]
    col_env = bpy.data.collections["Environment_Scene1"]
    col_char = bpy.data.collections["Character"]

    tb_root = bpy.data.objects["TBVector_Root"]
    tb_align = bpy.data.objects["TBVector_Slicing_Origin"]
    tb_whole = bpy.data.objects["TBVector V2.2 with Suction Cup"]
    cam2 = bpy.data.objects["Camera_2_Cough"]

    # 1. Append separated parts, section meshes, and reference cameras; deduplicate materials
    loaded, ref_cams = append_and_dedup_slicing_assets(col_s2, tb_align)

    # 2. Setup studio world gradient + Scene 1 light fade-out + Studio Key/Fill/Rim/Spot
    key_light, fill_light, rim_light, spot_light, spot_target = setup_studio_world_and_lights(col_s2, tb_root)

    # 3. Create Camera_3_Zoom with TRACK_TO Cam3_Target so it never swings away during zoom/orbit
    c3_data = bpy.data.cameras.new("Camera_3_Zoom")
    c3_data.lens = cam2.data.lens
    c3_data.sensor_width = cam2.data.sensor_width
    c3_data.clip_start = 0.02
    c3_data.clip_end = 100.0
    cam3 = bpy.data.objects.new("Camera_3_Zoom", c3_data)
    col_s2.objects.link(cam3)

    cam3_target = bpy.data.objects.new("Cam3_Target", None)
    cam3_target.empty_display_size = 0.05
    col_s2.objects.link(cam3_target)

    c3_trk = cam3.constraints.new('TRACK_TO')
    c3_trk.target = cam3_target
    c3_trk.track_axis = 'TRACK_NEGATIVE_Z'
    c3_trk.up_axis = 'UP_Y'

    # At S2_ZOOM_START (186), match Camera_2_Cough's exact location, target, and lens -> invisible switch
    cam2_target_world = Vector((-0.30, -0.36, 1.56))
    cam3.location = cam2.location.copy()
    cam3_target.location = cam2_target_world.copy()
    c3_data.lens = cam2.data.lens
    cam3.keyframe_insert(data_path="location", frame=S2_ZOOM_START)
    cam3_target.keyframe_insert(data_path="location", frame=S2_ZOOM_START)
    c3_data.keyframe_insert(data_path="lens", frame=S2_ZOOM_START)

    m_zoom = scene.timeline_markers.new("Cam3_Zoom", frame=S2_ZOOM_START)
    m_zoom.camera = cam3

    # Zoom end pose: match 'Kamera model utuh' hero close-up around assembled TBVector
    dev_center_world = tb_align.matrix_world @ Vector((-410.0, 50.0, 75.0))
    hero_loc, hero_rot = world_cam_from_slicing_ref(tb_align, ref_cams["Kamera model utuh"], dist_mult=1.08, target_mm=Vector((-410.0, 50.0, 75.0)))
    hero_target = dev_center_world

    # Mid-zoom front arc waypoint (frame 222) so camera orbits cleanly in front of device rather than cutting straight across
    v1 = (cam2.location - dev_center_world).normalized()
    v2 = (hero_loc - dev_center_world).normalized()
    v_mid = (v1 + v2).normalized()
    mid_loc = dev_center_world + v_mid * 1.15 + Vector((0.0, 0.0, 0.10))
    cam3.location = mid_loc
    cam3_target.location = cam2_target_world.lerp(hero_target, 0.5)
    c3_data.lens = 42.0
    mid_fr = (S2_ZOOM_START + S2_SWAP_FRAME) // 2
    cam3.keyframe_insert(data_path="location", frame=mid_fr)
    cam3_target.keyframe_insert(data_path="location", frame=mid_fr)
    c3_data.keyframe_insert(data_path="lens", frame=mid_fr)

    cam3.location = hero_loc
    cam3_target.location = hero_target
    c3_data.lens = ref_cams["Kamera model utuh"].data.lens
    cam3.keyframe_insert(data_path="location", frame=S2_SWAP_FRAME)
    cam3_target.keyframe_insert(data_path="location", frame=S2_SWAP_FRAME)
    c3_data.keyframe_insert(data_path="lens", frame=S2_SWAP_FRAME)

    # Smoothly hide Cough_Detected_Anchor & Cough_Wave_Ring_* during zoom-in (194..206)
    cough_anchor = bpy.data.objects.get("Cough_Detected_Anchor")
    if cough_anchor:
        cough_anchor.scale = (1.0, 1.0, 1.0)
        cough_anchor.keyframe_insert(data_path="scale", frame=194)
        cough_anchor.scale = (0.0001, 0.0001, 0.0001)
        cough_anchor.keyframe_insert(data_path="scale", frame=206)
        key_const_visibility(cough_anchor, 1, False)
        key_const_visibility(cough_anchor, 207, True)

    for rname in ("Cough_Wave_Ring_1", "Cough_Wave_Ring_2", "Cough_Wave_Ring_3"):
        robj = bpy.data.objects.get(rname)
        if robj:
            key_const_visibility(robj, 1, False)
            key_const_visibility(robj, 207, True)

    # Hide Scene 1 environment & character at S2_ROOM_HIDE_FRAME using a static list() snapshot!
    for col in (col_env, col_char):
        for obj in list(col.all_objects):
            if obj is None or obj.type in ('CAMERA', 'LIGHT'):
                continue
            if obj.name not in ("Reception_Glass_Main", "Reception_Glass_PostR", "Reception_Glass_PostMid"):
                key_const_visibility(obj, 1, False)
            key_const_visibility(obj, S2_ROOM_HIDE_FRAME, True)

    # 4. Swap TBVector V2.2 with Suction Cup -> 7 assembled parts at S2_SWAP_FRAME
    key_const_visibility(tb_whole, 1, False)
    key_const_visibility(tb_whole, S2_SWAP_FRAME, True)

    # Fade TBVector_Status_Light down during Explode/Callouts and Section Beats so cuts & parts read cleanly
    status_light = bpy.data.objects.get("TBVector_Status_Light")
    if status_light and status_light.data:
        status_light.data.energy = 2.5
        status_light.data.keyframe_insert(data_path="energy", frame=S2_EXPLODE_START)
        status_light.data.energy = 0.0
        status_light.data.keyframe_insert(data_path="energy", frame=S2_EXPLODE_START + 12)
        status_light.data.keyframe_insert(data_path="energy", frame=S2_OUTRO_START)
        status_light.data.energy = 2.5
        status_light.data.keyframe_insert(data_path="energy", frame=S2_OUTRO_START + 16)

    part_objs = [loaded[name] for name in PART_LOCS_MM.keys()]
    for pobj in part_objs:
        key_const_visibility(pobj, S2_SWAP_FRAME, False)
        key_const_visibility(pobj, S2_SECTION_START, True)

    # 5. EXPLODE animation (S2_EXPLODE_START .. S2_EXPLODE_END) with stagger & collision-free 07 slide-out
    stagger_order = [
        ("05 | Lengan dan dudukan suction cup", 0, 0),
        ("06 | Penutup atas", 6, 4),
        ("07 | Modul depan", 4, 0),
        ("Papan Raspberry Pi", 12, 8),
        ("Rangkaian elektronik bawah", 16, 12),
        ("Bodi utama", 0, 0),
        ("08 | Pelat bawah", 10, 4),
    ]
    for pname, start_off, end_off in stagger_order:
        pobj = loaded[pname]
        loc_asm, loc_exp = PART_LOCS_MM[pname]
        f0 = S2_EXPLODE_START + start_off
        f1 = S2_EXPLODE_END - end_off
        pobj.location = loc_asm
        pobj.keyframe_insert(data_path="location", frame=S2_SWAP_FRAME)
        pobj.keyframe_insert(data_path="location", frame=f0)

        if pname == "07 | Modul depan":
            # Slide forward -Y out of Bodi utama's front pocket BEFORE rising +Z
            loc_mid = Vector((loc_asm.x, loc_exp.y, loc_asm.z))
            f_mid = f0 + int((f1 - f0) * 0.35)
            pobj.location = loc_mid
            pobj.keyframe_insert(data_path="location", frame=f_mid)

        pobj.location = loc_exp
        pobj.keyframe_insert(data_path="location", frame=f1)
        pobj.keyframe_insert(data_path="location", frame=S2_REASSEMBLE_START)

    # Camera_3_Zoom pulls back to show full exploded stack at S2_EXPLODE_END
    stack_mid_mm = Vector((-415.0, 20.0, 182.0))
    stack_mid_world = tb_align.matrix_world @ stack_mid_mm
    exp_loc, exp_rot = world_cam_from_slicing_ref(tb_align, ref_cams["Kamera exploded view"], dist_mult=2.24, target_mm=stack_mid_mm)
    exp_rot = make_aim_rot(exp_loc, stack_mid_world)
    cam3.keyframe_insert(data_path="location", frame=S2_EXPLODE_START)
    cam3_target.keyframe_insert(data_path="location", frame=S2_EXPLODE_START)
    c3_data.keyframe_insert(data_path="lens", frame=S2_EXPLODE_START)

    cam3.location = exp_loc
    cam3_target.location = stack_mid_world
    c3_data.lens = 45.0
    cam3.keyframe_insert(data_path="location", frame=S2_EXPLODE_END)
    cam3_target.keyframe_insert(data_path="location", frame=S2_EXPLODE_END)
    c3_data.keyframe_insert(data_path="lens", frame=S2_EXPLODE_END)

    # 6. PART CALLOUTS (7 x 84 frames)
    bpy.context.view_layer.update()
    exp_right = (exp_rot.to_matrix() @ Vector((1, 0, 0))).normalized()
    exp_up = (exp_rot.to_matrix() @ Vector((0, 1, 0))).normalized()
    exp_fwd = (exp_rot.to_matrix() @ Vector((0, 0, -1))).normalized()

    # Dim Studio_Key slightly during callouts, restore afterward
    key_light.data.energy = 45.0
    key_light.data.keyframe_insert(data_path="energy", frame=S2_CALLOUT_START - 6)
    key_light.data.energy = 24.0
    key_light.data.keyframe_insert(data_path="energy", frame=S2_CALLOUT_START + 6)
    key_light.data.energy = 24.0
    key_light.data.keyframe_insert(data_path="energy", frame=S2_REASSEMBLE_START - 6)
    key_light.data.energy = 45.0
    key_light.data.keyframe_insert(data_path="energy", frame=S2_REASSEMBLE_START + 12)

    spot_light.data.energy = 0.0
    spot_light.data.keyframe_insert(data_path="energy", frame=S2_CALLOUT_START - 6)

    for idx, pid in enumerate(CALLOUT_ORDER):
        info = PART_LABELS[pid]
        pobj = loaded[info["obj_name"]]
        f_start = S2_CALLOUT_START + idx * S2_CALLOUT_DUR
        f_hold_in = f_start + 18
        f_hold_out = f_start + S2_CALLOUT_DUR - 14
        f_end = f_start + S2_CALLOUT_DUR - 1

        # World center of this exploded part
        part_world_center = tb_align.matrix_world @ PART_LOCS_MM[info["obj_name"]][1]
        is_wide = pid in ("05", "BODY")
        push_dist = 1.02 if pid == "05" else (0.96 if pid == "BODY" else (0.88 if pid == "06" else 0.80))
        aim_right = 0.135 if pid == "05" else (0.115 if pid == "BODY" else 0.085)
        badge_right = 0.245 if pid == "05" else (0.205 if pid == "BODY" else 0.165)
        cam_aim = part_world_center + exp_right * aim_right
        cam_pos = cam_aim - exp_fwd * push_dist + exp_up * 0.045

        cam3.location = cam_pos
        cam3_target.location = cam_aim
        c3_data.lens = 44.0
        cam3.keyframe_insert(data_path="location", frame=f_hold_in)
        cam3_target.keyframe_insert(data_path="location", frame=f_hold_in)
        c3_data.keyframe_insert(data_path="lens", frame=f_hold_in)

        cam3.keyframe_insert(data_path="location", frame=f_hold_out)
        cam3_target.keyframe_insert(data_path="location", frame=f_hold_out)
        c3_data.keyframe_insert(data_path="lens", frame=f_hold_out)

        # Track spotlight onto active part
        spot_target.location = part_world_center
        spot_target.keyframe_insert(data_path="location", frame=f_start + 6)
        spot_target.keyframe_insert(data_path="location", frame=f_end - 4)
        spot_light.data.energy = 18.0
        spot_light.data.keyframe_insert(data_path="energy", frame=f_hold_in)
        spot_light.data.keyframe_insert(data_path="energy", frame=f_hold_out)

        # Create billboard callout badge + leader line
        anchor, sock_l, sock_r, line, l_objs = create_callout_badge(
            f"Part_{pid}", info["badge_num"], info["title"], info["body"], info["color"], cam3, col_s2
        )
        # Badge sits cleanly to the right of the part without overlapping wide parts
        badge_pos = part_world_center + exp_right * badge_right + exp_up * 0.05 - exp_fwd * 0.04
        anchor.location = badge_pos

        # Attach leader line from left socket of badge to part center
        line.parent = sock_l
        line.location = (0, 0, 0)
        part_target = bpy.data.objects.new(f"Label_Part_{pid}_Target", None)
        col_s2.objects.link(part_target)
        part_target.parent = pobj
        part_target.location = (0, 0, 0)
        st = line.constraints.new('STRETCH_TO')
        st.target = part_target
        st.rest_length = 1.0
        st.volume = 'NO_VOLUME'
        key_const_visibility(part_target, 1, True)
        key_const_visibility(part_target, f_start + 8, False)
        key_const_visibility(part_target, f_end, True)

        for lo in l_objs:
            key_const_visibility(lo, f_start + 8, False)
            key_const_visibility(lo, f_end, True)

        anchor.scale = (0.0001, 0.0001, 0.0001)
        anchor.keyframe_insert(data_path="scale", frame=f_start + 8)
        anchor.scale = (1.0, 1.0, 1.0)
        anchor.keyframe_insert(data_path="scale", frame=f_hold_in + 4)
        anchor.keyframe_insert(data_path="scale", frame=f_hold_out - 2)
        anchor.scale = (0.0001, 0.0001, 0.0001)
        anchor.keyframe_insert(data_path="scale", frame=f_end)

    spot_light.data.energy = 0.0
    spot_light.data.keyframe_insert(data_path="energy", frame=S2_REASSEMBLE_START)

    # 7. RE-ASSEMBLE for Section Beats (S2_REASSEMBLE_START .. S2_SECTION_START)
    for pname in PART_LOCS_MM.keys():
        pobj = loaded[pname]
        loc_asm, loc_exp = PART_LOCS_MM[pname]
        if pname == "07 | Modul depan":
            loc_mid = Vector((loc_asm.x, loc_exp.y, loc_asm.z))
            pobj.location = loc_mid
            pobj.keyframe_insert(data_path="location", frame=S2_SECTION_START - 12)
        pobj.location = loc_asm
        pobj.keyframe_insert(data_path="location", frame=S2_SECTION_START - 1)

    cam3.location = hero_loc
    cam3_target.location = hero_target
    c3_data.lens = ref_cams["Kamera model utuh"].data.lens
    cam3.keyframe_insert(data_path="location", frame=S2_SECTION_START - 1)
    cam3_target.keyframe_insert(data_path="location", frame=S2_SECTION_START - 1)
    c3_data.keyframe_insert(data_path="lens", frame=S2_SECTION_START - 1)

    # 8. FOUR SECTION (IRISAN) BEATS (05, 06, 07, 08)
    for idx, sid in enumerate(["05", "06", "07", "08"]):
        sinfo = SECTION_LABELS[sid]
        f0 = S2_SECTION_START + idx * S2_SECTION_DUR
        f_slide_start = f0 + 10
        f_slide_end = f0 + 30
        f_end = f0 + S2_SECTION_DUR - 1

        shown_obj = loaded[sinfo["shown"]]
        rem_obj = loaded[sinfo["removed"]]
        around_obj = loaded[sinfo["around"]]

        # Show all 3 objects at beat start; slide removed_obj away & hide it
        for o in (shown_obj, rem_obj, around_obj):
            key_const_visibility(o, f0, False)
            key_const_visibility(o, f_end + 1, True)

        rem_obj.location = (0.0, 0.0, 0.0)
        rem_obj.keyframe_insert(data_path="location", frame=f_slide_start)
        rem_obj.location = sinfo["slide_delta"]
        rem_obj.keyframe_insert(data_path="location", frame=f_slide_end)
        set_bezier_ease(rem_obj, ("location",))
        key_const_visibility(rem_obj, f_slide_end + 1, True)

        # Create Section Camera from slicing reference camera (pulled back 1.35x, 42mm lens so label has clean room)
        ref_cam = ref_cams[sinfo["cam_ref"]]
        sc_loc, sc_rot = world_cam_from_slicing_ref(tb_align, ref_cam, dist_mult=1.35, target_mm=Vector((-410.0, 40.0, 65.0)))
        sc_data = bpy.data.cameras.new(f"Cam_Irisan_{sid}")
        sc_data.lens = 42.0
        sc_data.clip_start = 0.02
        sc_data.clip_end = 100.0
        sc_obj = bpy.data.objects.new(f"Cam_Irisan_{sid}", sc_data)
        col_s2.objects.link(sc_obj)
        sc_obj.location = sc_loc
        sc_obj.rotation_euler = sc_rot

        m_sec = scene.timeline_markers.new(f"Cam_Irisan_{sid}", frame=f0)
        m_sec.camera = sc_obj

        # Place section billboard label in upper-left quadrant of camera view, guaranteed inside frame
        sc_right = (sc_rot.to_matrix() @ Vector((1, 0, 0))).normalized()
        sc_up = (sc_rot.to_matrix() @ Vector((0, 1, 0))).normalized()
        sc_fwd = (sc_rot.to_matrix() @ Vector((0, 0, -1))).normalized()

        bpy.context.view_layer.update()
        cut_center = get_slicing_world_center(shown_obj, tb_align)
        depth = max(0.65, (cut_center - sc_loc).dot(sc_fwd))
        screen_center = sc_loc + sc_fwd * depth

        anchor, sock_l, sock_r, line, l_objs = create_callout_badge(
            f"Sec_{sid}", sinfo["badge_num"], sinfo["title"], sinfo["body"], sinfo["color"], sc_obj, col_s2
        )
        sec_right_off = 0.185 if sid == "08" else 0.16
        sec_up_off = 0.145 if sid == "08" else 0.115
        anchor.location = screen_center - sc_right * sec_right_off + sc_up * sec_up_off

        sec_target = bpy.data.objects.new(f"Label_Sec_{sid}_Target", None)
        col_s2.objects.link(sec_target)
        sec_target.location = cut_center
        # Badge is on the left, so attach leader line to right socket (sock_r)
        line.parent = sock_r
        line.location = (0, 0, 0)
        st = line.constraints.new('STRETCH_TO')
        st.target = sec_target
        st.rest_length = 1.0
        st.volume = 'NO_VOLUME'
        key_const_visibility(sec_target, 1, True)
        key_const_visibility(sec_target, f_slide_start + 8, False)
        key_const_visibility(sec_target, f_end + 1, True)

        for lo in l_objs:
            key_const_visibility(lo, f_slide_start + 8, False)
            key_const_visibility(lo, f_end + 1, True)

        anchor.scale = (0.0001, 0.0001, 0.0001)
        anchor.keyframe_insert(data_path="scale", frame=f_slide_start + 8)
        anchor.scale = (1.0, 1.0, 1.0)
        anchor.keyframe_insert(data_path="scale", frame=f_slide_end + 4)
        anchor.keyframe_insert(data_path="scale", frame=f_end - 4)
        anchor.scale = (0.0001, 0.0001, 0.0001)
        anchor.keyframe_insert(data_path="scale", frame=f_end)

    # 9. OUTRO (S2_OUTRO_START .. S2_SCENE_END)
    # Show re-assembled 7 parts, pull camera back to clean hero view, show TBVector end title
    for pobj in part_objs:
        key_const_visibility(pobj, S2_OUTRO_START, False)

    out_data = bpy.data.cameras.new("Camera_Outro")
    out_data.lens = 42.0
    out_data.clip_start = 0.02
    out_data.clip_end = 100.0
    cam_outro = bpy.data.objects.new("Camera_Outro", out_data)
    col_s2.objects.link(cam_outro)

    # Start from last section camera pose and ease back to hero framing
    last_sc_loc, last_sc_rot = world_cam_from_slicing_ref(tb_align, ref_cams["Kamera irisan 08"], dist_mult=1.35, target_mm=Vector((-410.0, 40.0, 65.0)))
    cam_outro.location = last_sc_loc
    cam_outro.rotation_euler = last_sc_rot
    cam_outro.keyframe_insert(data_path="location", frame=S2_OUTRO_START)
    cam_outro.keyframe_insert(data_path="rotation_euler", frame=S2_OUTRO_START)

    outro_loc, outro_rot = world_cam_from_slicing_ref(tb_align, ref_cams["Kamera model utuh"], dist_mult=1.35, target_mm=Vector((-415.0, 75.0, 75.0)))
    outro_up = (outro_rot.to_matrix() @ Vector((0, 1, 0))).normalized()
    outro_fwd = (outro_rot.to_matrix() @ Vector((0, 0, -1))).normalized()
    # Aim slightly above device center so device sits nicely below the title card
    outro_aim = (tb_align.matrix_world @ Vector((-415.0, 85.0, 75.0))) + outro_up * 0.07
    outro_rot = make_aim_rot(outro_loc, outro_aim)

    cam_outro.location = outro_loc
    cam_outro.rotation_euler = outro_rot
    cam_outro.keyframe_insert(data_path="location", frame=S2_OUTRO_START + S2_OUTRO_MOVE_DUR)
    cam_outro.keyframe_insert(data_path="rotation_euler", frame=S2_OUTRO_START + S2_OUTRO_MOVE_DUR)

    m_outro = scene.timeline_markers.new("Cam_Outro", frame=S2_OUTRO_START)
    m_outro.camera = cam_outro

    out_anchor, out_objs = create_outro_card(cam_outro, col_s2)
    dev_asm_center = tb_align.matrix_world @ Vector((-415.0, 85.0, 75.0))
    out_anchor.location = dev_asm_center + outro_up * 0.19 - outro_fwd * 0.05
    for lo in out_objs:
        key_const_visibility(lo, S2_OUTRO_START + 18, False)
    out_anchor.scale = (0.0001, 0.0001, 0.0001)
    out_anchor.keyframe_insert(data_path="scale", frame=S2_OUTRO_START + 18)
    out_anchor.scale = (1.0, 1.0, 1.0)
    out_anchor.keyframe_insert(data_path="scale", frame=S2_OUTRO_START + S2_OUTRO_MOVE_DUR)

    # Smooth easing on animated cameras & exploded parts
    set_bezier_ease(cam3, ("location",))
    set_bezier_ease(cam3_target, ("location",))
    set_bezier_ease(cam_outro, ("location", "rotation_euler"))
    for pobj in part_objs:
        set_bezier_ease(pobj, ("location",))

    # Remove temporary reference cameras from slicing .blend so Scene2_Explainer stays tidy
    for rcam in ref_cams.values():
        bpy.data.objects.remove(rcam, do_unlink=True)

    # Ensure final render settings stay 1920x1080, 24fps, FFmpeg MP4 H.264
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = 'VIDEO'
    scene.render.image_settings.file_format = 'FFMPEG'
    scene.render.ffmpeg.format = 'MPEG4'
    scene.render.ffmpeg.codec = 'H264'
    scene.render.ffmpeg.constant_rate_factor = 'MEDIUM'
    scene.render.filepath = os.path.join(OUT_DIR, "tbvector_master.mp4")

    # Reset active scene camera to Camera_1_Wide (markers switch cameras automatically during playback/render)
    scene.camera = bpy.data.objects["Camera_1_Wide"]
    scene.frame_set(1)

    bpy.ops.wm.save_as_mainfile(filepath=OUT_MASTER_BLEND)
    print(f"Saved {OUT_MASTER_BLEND} (frame range 1..{S2_SCENE_END})")

    # Render low-resolution verification stills (960x540 PNG) without modifying saved master.blend
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    if hasattr(scene.render.image_settings, "media_type"):
        scene.render.image_settings.media_type = 'IMAGE'
    scene.render.image_settings.file_format = 'PNG'

    def get_cam_for_frame(fr):
        best_m = None
        for m in scene.timeline_markers:
            if m.frame <= fr and m.camera is not None:
                if best_m is None or m.frame > best_m.frame:
                    best_m = m
        return best_m.camera if best_m else scene.camera

    stills = [
        # Scene 1 regression checks
        (75, "s2_reg_s1_f075.png"),
        (156, "s2_reg_s1_f156.png"),
        (170, "s2_reg_s1_f170.png"),
        # Scene 2 zoom & swap pair
        (185, "s2_01_before_zoom_f185.png"),
        (222, "s2_02_mid_zoom_f222.png"),
        (S2_SWAP_FRAME - 1, "s2_03a_swap_before_f257.png"),
        (S2_SWAP_FRAME, "s2_03b_swap_after_f258.png"),
        (S2_EXPLODE_END, "s2_04_exploded_f334.png"),
    ]
    # 7 callout stills
    for idx, pid in enumerate(CALLOUT_ORDER):
        mid_fr = S2_CALLOUT_START + idx * S2_CALLOUT_DUR + S2_CALLOUT_DUR // 2
        stills.append((mid_fr, f"s2_05_callout_{idx+1}_{pid}_f{mid_fr}.png"))
    # 4 section beat stills
    for idx, sid in enumerate(["05", "06", "07", "08"]):
        mid_fr = S2_SECTION_START + idx * S2_SECTION_DUR + 46
        stills.append((mid_fr, f"s2_06_section_{sid}_f{mid_fr}.png"))
    # Outro still
    stills.append((S2_SCENE_END - 16, f"s2_07_outro_f{S2_SCENE_END - 16}.png"))

    for fr, fname in stills:
        scene.frame_set(fr)
        scene.camera = get_cam_for_frame(fr)
        scene.render.filepath = os.path.join(OUT_DIR, fname)
        bpy.ops.render.render(write_still=True)

    print(f"Rendered {len(stills)} verification stills successfully.")


if __name__ == "__main__":
    main()
