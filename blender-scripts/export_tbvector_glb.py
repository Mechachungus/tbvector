import bpy
import os
import json
import math
from mathutils import Vector

import sys
_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)
import config

BASE = config.PROJECT_ROOT
SLICING_BLEND = os.path.join(BASE, "TBVector - Exploded View", "TBVector - 3D Slicing.blend")
OUT_GLB = os.path.join(BASE, "website", "public", "models", "tbvector.glb")
OUT_REPORT = os.path.join(config.MASTER_OUTPUT_DIR, "glb_export_report.json")

# Source object -> (target GLB node name, assembled mm location, decimate ratio)
PART_SPECS = [
    ("05 | Lengan dan dudukan suction cup", "part_05_arm_mount", Vector((-420.1822, 169.7672, 90.0553)), 0.75),
    ("06 | Penutup atas", "part_06_top_cover", Vector((-405.6033, 40.5587, 89.4918)), 1.0),
    ("Papan Raspberry Pi", "part_rpi", Vector((-406.1088, 38.9510, 48.1818)), 0.90),
    ("07 | Modul depan", "part_07_front_module", Vector((-405.6441, -27.9653, 49.4272)), 0.55),
    ("Rangkaian elektronik bawah", "part_electronics", Vector((-405.7448, 40.5587, 20.8918)), 0.85),
    ("Bodi utama", "part_body", Vector((-405.5972, 29.2970, 47.9918)), 1.0),
    ("08 | Pelat bawah", "part_08_bottom_plate", Vector((-405.6476, 40.5787, 19.2418)), 1.0),
]

SECTION_SPECS = [
    ("05 | Sisi yang ditampilkan", "section_05_shown", Vector((0.0, 0.0, 0.0)), 0.70),
    ("05 | Sisi lepas", "section_05_removed", Vector((0.0, 0.0, 0.0)), 0.70),
    ("06 | Sisi yang ditampilkan", "section_06_shown", Vector((0.0, 0.0, 0.0)), 1.0),
    ("06 | Sisi lepas", "section_06_removed", Vector((0.0, 0.0, 0.0)), 1.0),
    ("07 | Sisi yang ditampilkan", "section_07_shown", Vector((0.0, 0.0, 0.0)), 0.50),
    ("07 | Sisi lepas", "section_07_removed", Vector((0.0, 0.0, 0.0)), 0.55),
    ("08 | Sisi yang ditampilkan", "section_08_shown", Vector((0.0, 0.0, 0.0)), 0.80),
    ("08 | Sisi lepas", "section_08_removed", Vector((0.0, 0.0, 0.0)), 0.85),
]

# Assembled device center in Blender mm coordinates (from TBVector | Model utuh bbox)
ASM_CENTER_MM = Vector((-420.1822, 110.1630, 76.6147))

PRESERVE_MATS = {
    "13,38,62",
    "0,255,0",
    "255,0,0",
    "05 | Permukaan irisan",
    "06 | Permukaan irisan",
    "07 | Permukaan irisan",
    "08 | Permukaan irisan",
}


def get_mat_props(mat):
    if not mat or not mat.node_tree:
        return ((0.5, 0.5, 0.5), 0.0, 0.5)
    bsdf = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if not bsdf:
        return ((0.5, 0.5, 0.5), 0.0, 0.5)
    bc = tuple(float(x) for x in bsdf.inputs["Base Color"].default_value[:3])
    met = float(bsdf.inputs["Metallic"].default_value)
    rough = float(bsdf.inputs["Roughness"].default_value)
    return (bc, met, rough)


def color_dist(p1, p2):
    c1, m1, _ = p1
    c2, m2, _ = p2
    dc = math.sqrt((c1[0] - c2[0]) ** 2 + (c1[1] - c2[1]) ** 2 + (c1[2] - c2[2]) ** 2)
    dm = abs(m1 - m2) * 0.5
    return dc + dm


def merge_materials(objs, max_merged_clusters=14):
    """Merge non-preserved materials into ~14 clean palette materials while preserving display/LED/cut materials."""
    # Count polygon usage per material across all exported objects
    poly_counts = {}
    mat_refs = {}
    for obj in objs:
        for p in obj.data.polygons:
            if p.material_index < len(obj.material_slots):
                m = obj.material_slots[p.material_index].material
                if m:
                    poly_counts[m.name] = poly_counts.get(m.name, 0) + 1
                    mat_refs[m.name] = m

    # Sort non-preserved materials by polygon usage descending
    candidates = [n for n in poly_counts.keys() if n not in PRESERVE_MATS]
    candidates.sort(key=lambda n: -poly_counts[n])

    clusters = []  # list of {"rep_props": ..., "rep_mat": ..., "members": [...], "polys": int}
    threshold = 0.11

    for mname in candidates:
        props = get_mat_props(mat_refs[mname])
        best_c = None
        best_d = 999.0
        for c in clusters:
            d = color_dist(props, c["rep_props"])
            if d < best_d:
                best_d = d
                best_c = c
        if best_c is not None and best_d <= threshold:
            best_c["members"].append(mname)
            best_c["polys"] += poly_counts[mname]
        else:
            clusters.append({
                "rep_props": props,
                "rep_mat": mat_refs[mname],
                "members": [mname],
                "polys": poly_counts[mname],
            })

    # If still > max_merged_clusters, merge smallest clusters into nearest cluster
    while len(clusters) > max_merged_clusters:
        clusters.sort(key=lambda c: c["polys"])
        smallest = clusters.pop(0)
        best_c = min(clusters, key=lambda c: color_dist(smallest["rep_props"], c["rep_props"]))
        best_c["members"].extend(smallest["members"])
        best_c["polys"] += smallest["polys"]

    # Create clean named palette materials for each cluster
    remap = {}
    for idx, c in enumerate(sorted(clusters, key=lambda x: -x["polys"])):
        bc, met, rough = c["rep_props"]
        # Name sensibly by brightness/hue
        lum = 0.2126 * bc[0] + 0.7152 * bc[1] + 0.0722 * bc[2]
        if bc[0] > 0.35 and bc[1] < 0.15 and bc[2] < 0.15:
            label = "Red_Accent"
        elif bc[1] > 0.25 and bc[0] < 0.15 and bc[2] < 0.30:
            label = "PCB_Green"
        elif bc[0] > 0.55 and bc[1] > 0.40 and bc[2] < 0.25:
            label = "Gold_Pins"
        elif bc[2] > 0.25 and bc[0] < 0.15:
            label = "Blue_Accent"
        elif lum < 0.03:
            label = "Housing_Black"
        elif lum < 0.12:
            label = "Dark_Grey"
        elif lum < 0.40:
            label = "Mid_Grey"
        elif lum < 0.75:
            label = "Light_Silver"
        else:
            label = "White_Plastic"

        clean_name = f"Mat_{idx+1:02d}_{label}"
        new_mat = bpy.data.materials.new(clean_name)
        new_mat.use_nodes = True
        bsdf = new_mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (*bc, 1.0)
            bsdf.inputs["Metallic"].default_value = met
            bsdf.inputs["Roughness"].default_value = max(0.2, min(0.85, rough))
        for mname in c["members"]:
            remap[mname] = new_mat

    # Configure preserved LED/display materials nicely
    if "0,255,0" in mat_refs:
        m = mat_refs["0,255,0"]
        bsdf = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (0.04, 0.90, 0.20, 1.0)
            if "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = (0.04, 0.95, 0.25, 1.0)
                bsdf.inputs["Emission Strength"].default_value = 2.0
    if "13,38,62" in mat_refs:
        m = mat_refs["13,38,62"]
        bsdf = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (0.015, 0.12, 0.08, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.22
            if "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = (0.04, 0.85, 0.30, 1.0)
                bsdf.inputs["Emission Strength"].default_value = 1.2
    if "255,0,0" in mat_refs:
        m = mat_refs["255,0,0"]
        bsdf = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (0.85, 0.03, 0.03, 1.0)

    # Reassign polygon material indices to compacted per-object material list
    for obj in objs:
        mesh = obj.data
        old_slots = [s.material for s in obj.material_slots]
        new_mat_list = []
        new_mat_to_idx = {}
        poly_target_indices = []

        for p in mesh.polygons:
            old_m = old_slots[p.material_index] if p.material_index < len(old_slots) else None
            if old_m is None:
                target_m = remap.get(candidates[0])
            elif old_m.name in PRESERVE_MATS:
                target_m = old_m
            else:
                target_m = remap.get(old_m.name, old_m)

            if target_m.name not in new_mat_to_idx:
                new_mat_to_idx[target_m.name] = len(new_mat_list)
                new_mat_list.append(target_m)
            poly_target_indices.append(new_mat_to_idx[target_m.name])

        # IMPORTANT: mesh.materials.clear() resets every polygon's material_index to 0,
        # so rebuild the material slots first and assign material_index afterwards.
        mesh.materials.clear()
        for m in new_mat_list:
            mesh.materials.append(m)
        if poly_target_indices:
            mesh.polygons.foreach_set("material_index", poly_target_indices)
        mesh.update()

    # Purge unused materials
    for m in list(bpy.data.materials):
        if m.users == 0:
            bpy.data.materials.remove(m)


def main():
    os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)

    all_specs = PART_SPECS + SECTION_SPECS
    src_names = [s[0] for s in all_specs]
    with bpy.data.libraries.load(SLICING_BLEND, link=False) as (df, dt):
        dt.objects = [n for n in src_names if n in df.objects]

    scene = bpy.context.scene
    objs = []
    poly_stats = []

    for src_name, node_name, asm_mm, dec_ratio in all_specs:
        obj = bpy.data.objects[src_name]
        scene.collection.objects.link(obj)
        obj.name = node_name
        obj.data.name = f"{node_name}_mesh"

        # Place at assembled mm location centered around ASM_CENTER_MM, then convert mm -> meters
        obj.location = (asm_mm - ASM_CENTER_MM) * 0.001
        obj.rotation_euler = (0.0, 0.0, 0.0)
        obj.scale = (0.001, 0.001, 0.001)

        # Apply scale so mesh vertices are in meters
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

        # Put each part's origin at its own geometric bounding center
        bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')

        polys_before = len(obj.data.polygons)
        if dec_ratio < 0.99:
            mod = obj.modifiers.new("Decimate", 'DECIMATE')
            mod.decimate_type = 'COLLAPSE'
            mod.ratio = dec_ratio
            mod.use_collapse_triangulate = True
            bpy.ops.object.modifier_apply(modifier=mod.name)
        polys_after = len(obj.data.polygons)

        # Mark section nodes hidden by default
        is_section = node_name.startswith("section_")
        if is_section:
            obj["hidden_by_default"] = True

        objs.append(obj)
        poly_stats.append({
            "source": src_name,
            "node": node_name,
            "polys_before": polys_before,
            "polys_after": polys_after,
            "world_pos_blender_m": [round(v, 5) for v in obj.location],
            "gltf_pos_yup_m": [round(obj.location.x, 5), round(obj.location.z, 5), round(-obj.location.y, 5)],
            "dims_m": [round(v, 5) for v in obj.dimensions],
        })

    # Merge materials cleanly
    merge_materials(objs, max_merged_clusters=14)
    final_mats = sorted([m.name for m in bpy.data.materials])

    bpy.ops.object.select_all(action='SELECT')

    # Export GLB with Draco compression (check available glTF properties)
    bpy.ops.export_scene.gltf(
        filepath=OUT_GLB,
        export_format='GLB',
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_extras=True,
        export_materials='EXPORT',
        export_draco_mesh_compression_enable=True,
        export_draco_mesh_compression_level=6,
        export_draco_position_quantization=14,
        export_draco_normal_quantization=10,
        export_draco_texcoord_quantization=12,
    )

    glb_size = os.path.getsize(OUT_GLB)
    total_before = sum(p["polys_before"] for p in poly_stats)
    total_after = sum(p["polys_after"] for p in poly_stats)

    report = {
        "glb_path": config.repo_relpath(OUT_GLB),
        "glb_size_bytes": glb_size,
        "glb_size_mb": round(glb_size / (1024 * 1024), 3),
        "total_polys_before": total_before,
        "total_polys_after": total_after,
        "material_count": len(final_mats),
        "materials": final_mats,
        "preserved_present": [m for m in PRESERVE_MATS if m in final_mats],
        "nodes": poly_stats,
    }
    with open(OUT_REPORT, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(f"\nExported GLB: {OUT_GLB}")
    print(f"GLB size: {report['glb_size_mb']} MB ({glb_size} bytes)")
    print(f"Polygons: {total_before} -> {total_after}")
    print(f"Materials ({len(final_mats)}): {final_mats}")
    for p in poly_stats:
        print(f"  {p['node']:24s} polys={p['polys_before']:6d}->{p['polys_after']:6d} gltf_pos={p['gltf_pos_yup_m']} dims={p['dims_m']}")


if __name__ == "__main__":
    main()
