"""Read-only audit of the v2 reworked 5656_final.blend in a fresh process.

Measures the saved root/camera animation curves and the evaluated rubber-foot
height against the authored studio floor plane on every one of the 288 frames.
No datablock is edited or saved by this script.
"""
import bpy
import hashlib
import json
from collections import Counter
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree

scene = bpy.context.scene
root = bpy.data.objects["ROOT_Product_ExplodedRig"]
floor = bpy.data.objects["STUDIO_Seamless_Floor"]
FLOOR_TOP_Z = -0.00005  # measured authored studio floor plane used by scale_anim.py
rbw = scene.rigidbody_world
pc = rbw.point_cache if rbw else None
coll = rbw.collection if rbw else None
mesh_objs = [o for o in scene.objects if o.type == "MESH"]
curve_objs = [o for o in scene.objects if o.type == "CURVE"]
owned = []
for ob in list(mesh_objs) + list(curve_objs):
    cur = ob
    while cur is not None and cur != root:
        cur = cur.parent
    if cur == root:
        owned.append(ob)

foot_objects = sorted((o for o in owned if o.type == "MESH" and o.name.startswith("Foot_Rubber_")),
                      key=lambda o: o.name)
assert len(foot_objects) == 4
attached_objects = sorted((o for o in owned if o.type == "MESH" and
                           (o.name.startswith("Foot_Rubber_") or o.name.startswith("Fastener_Steel_"))),
                          key=lambda o: o.name)
assert len(attached_objects) == 8
attached_in_root = {o.name: [] for o in attached_objects}
electrode_objects = sorted((o for o in owned if o.type == "MESH" and o.name.startswith("Electrode_")),
                           key=lambda o: o.name)
samples = []
contact_samples = []


def evaluated_world_zs(ob, dg):
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    try:
        mw = ev.matrix_world
        return [(mw @ v.co).z for v in me.vertices]
    finally:
        ev.to_mesh_clear()


for f in range(scene.frame_start, scene.frame_end + 1):
    scene.frame_set(f)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    er = root.evaluated_get(dg)
    z = er.matrix_world.translation.z
    e = er.matrix_world.to_euler("XYZ")
    cam = scene.camera.evaluated_get(dg)
    cz = cam.matrix_world.translation
    row = {"frame": f, "root_z_m": round(z, 8),
           "root_rot_rad": [round(e.x, 8), round(e.y, 8), round(e.z, 8)],
           "camera_z_m": round(cz.z, 6), "camera_xy_m": [round(cz.x, 6), round(cz.y, 6)]}
    samples.append(row)
    foot_min = {}
    for fo in foot_objects:
        foot_min[fo.name] = min(evaluated_world_zs(fo, dg))
    root_inv = er.matrix_world.inverted_safe()
    for ao in attached_objects:
        ae = ao.evaluated_get(dg)
        loc = (root_inv @ ae.matrix_world).translation
        attached_in_root[ao.name].append((f, float(loc.x), float(loc.y), float(loc.z)))
    lowest = min(foot_min.values())
    clearance = lowest - FLOOR_TOP_Z
    if -1e-7 < clearance < 0.0:
        clearance = 0.0  # float32 vertex rounding around exact contact
    contact_samples.append({"frame": f, "root_z_m": round(z, 8),
                            "lowest_foot_vertex_z_m": round(lowest, 8),
                            "min_foot_clearance_over_floor_m": round(clearance, 8),
                            "per_foot_min_z_m": {k: round(v, 8) for k, v in foot_min.items()}})

# Check the authored floor top plane near the product footprint, read-only.
scene.frame_set(1)
bpy.context.view_layer.update()
eo = floor.evaluated_get(bpy.context.evaluated_depsgraph_get())
em = eo.to_mesh()
try:
    mw = eo.matrix_world
    verts = [mw @ v.co for v in em.vertices]
    polys = [tuple(p.vertices) for p in em.polygons]
    tree = BVHTree.FromPolygons(verts, polys)
    hits = []
    for x, y in ((0.0, 0.0), (-0.12, -0.12), (0.12, 0.12), (-0.12, 0.12), (0.12, -0.12)):
        loc, normal, idx, dist = tree.ray_cast(Vector((x, y, 1.0)), Vector((0.0, 0.0, -1.0)))
        hits.append(None if loc is None else float(loc.z))
finally:
    eo.to_mesh_clear()
floor_probe = {"object": floor.name, "raycast_down_at_xy_center_and_corners_z_m": [None if z is None else round(z, 8) for z in hits],
               "measured_floor_top_z_m": round(max(z for z in hits if z is not None), 8),
               "assumed_plane_z_m": FLOOR_TOP_Z}

cam_by_frame = {r["frame"]: r for r in samples}
seq_6_9 = [r["camera_z_m"] for r in samples if 145 <= r["frame"] <= 217]
foot_by_frame = {r["frame"]: r for r in contact_samples}
rest_frames = list(range(278, 289))
rest_zs = [samples[f - 1]["root_z_m"] for f in rest_frames]
rest_clearances = [contact_samples[f - 1]["min_foot_clearance_over_floor_m"] for f in rest_frames]
rest_rots = [max(abs(v) for v in samples[f - 1]["root_rot_rad"]) for f in rest_frames]

proxies = []
if coll:
    for ob in sorted(coll.objects, key=lambda o: o.name):
        rb = ob.rigid_body
        proxies.append({"name": ob.name, "rigid_type": rb.type if rb else None,
                        "mass": rb.mass if rb else None,
                        "restitution": rb.restitution if rb else None})

blend_path = Path(bpy.data.filepath)
h = hashlib.sha256()
with blend_path.open("rb") as fh:
    while chunk := fh.read(1 << 20):
        h.update(chunk)

report = {
    "file": str(blend_path), "bytes": blend_path.stat().st_size, "sha256": h.hexdigest(),
    "blender_version": bpy.app.version_string, "blender_build_commit": bpy.app.build_commit_timestamp,
    "scene": scene.name, "frame_start": scene.frame_start, "frame_end": scene.frame_end,
    "fps": scene.render.fps / scene.render.fps_base, "duration_s": (scene.frame_end - scene.frame_start + 1) / (scene.render.fps / scene.render.fps_base),
    "resolution": [scene.render.resolution_x, scene.render.resolution_y], "resolution_percentage": scene.render.resolution_percentage,
    "render_engine": scene.render.engine, "cycles_samples": scene.cycles.samples,
    "cycles_denoiser": scene.cycles.denoiser, "cycles_max_bounces": scene.cycles.max_bounces,
    "color_management": {"view_transform": scene.view_settings.view_transform, "look": scene.view_settings.look,
                         "exposure": scene.view_settings.exposure, "gamma": scene.view_settings.gamma},
    "image_settings": {"file_format": scene.render.image_settings.file_format, "color_mode": scene.render.image_settings.color_mode,
                       "color_depth": scene.render.image_settings.color_depth},
    "active_camera": scene.camera.name if scene.camera else None,
    "official_lens_mm": scene.camera.data.lens if scene.camera else None,
    "renderable_camera_count": sum(1 for o in scene.objects if o.type == "CAMERA" and not o.hide_render),
    "object_type_counts": dict(sorted(Counter(o.type for o in scene.objects).items())),
    "mesh_objects": len(mesh_objs), "curve_objects": len(curve_objs), "product_lineage_objects": len(owned),
    "collections": sorted(c.name for c in bpy.data.collections),
    "materials": sorted(m.name for m in bpy.data.materials),
    "texture_image_datablocks": len(bpy.data.images),
    "external_libraries": len(bpy.data.libraries),
    "text_datablocks": sorted(t.name for t in bpy.data.texts),
    "rigid_world_present": rbw is not None,
    "rigid_point_cache_is_baked": bool(pc.is_baked) if pc else False,
    "rigid_use_disk_cache": bool(pc.use_disk_cache) if pc else False,
    "rigid_cache_frame_range": [pc.frame_start, pc.frame_end] if pc else None,
    "rigid_time_scale": rbw.time_scale if rbw else None,
    "rigid_collection": coll.name if coll else None,
    "rigid_collection_members": proxies,
            "rigid_collection_hide_render": coll.hide_render if coll else None,
            "electrode_uniform_finish": {},
            "attached_layer_rigidity": {},
    "scene_custom_properties": {k: scene[k] for k in scene.keys() if isinstance(scene[k], (str, int, float))},
    "root_eval_samples": samples,
    "root_z_at": {str(f): samples[f - 1]["root_z_m"] for f in (1, 49, 86, 145, 217, 246, 252, 260, 263, 268, 272, 276, 277, 278, 283, 288)},
    "camera_z_at": {str(f): cam_by_frame[f]["camera_z_m"] for f in (1, 49, 86, 145, 181, 217, 238, 250, 254, 258, 263, 270, 278, 288)},
    "camera_6_to_9s": {"frames_inclusive": [145, 217], "z_start_m": cam_by_frame[145]["camera_z_m"],
                       "z_end_m": cam_by_frame[217]["camera_z_m"],
                       "descent_m": round(cam_by_frame[217]["camera_z_m"] - cam_by_frame[145]["camera_z_m"], 6),
                       "max_one_frame_drop_m": round(max(seq_6_9[i] - seq_6_9[i + 1] for i in range(len(seq_6_9) - 1)), 6),
                       "strictly_descending_every_frame": all(seq_6_9[i] > seq_6_9[i + 1] for i in range(len(seq_6_9) - 1))},
    "floor_probe": floor_probe,
    "foot_contact_summary": {
        "tracked_feet": [o.name for o in foot_objects],
        "definition": "min world-space evaluated vertex Z of the four visible rubber feet minus authored floor top Z; zero means touching, positive means airborne",
        "start_hover_clearance_m": {str(f): foot_by_frame[f]["min_foot_clearance_over_floor_m"] for f in (1, 49, 86, 145, 217, 252, 263, 268, 270, 272, 276, 277, 278, 283, 288)},
        "min_clearance_all_frames_m": min(r["min_foot_clearance_over_floor_m"] for r in contact_samples),
        "min_root_rot_abs_rest_278_288_rad": min(rest_rots),
        "max_root_rot_abs_rest_278_288_rad": max(rest_rots),
    },
    "final_rest_constant_283_288_at_release": all(abs(z - (-0.00005)) < 1e-7 for z in rest_zs),
    "final_rest_locked_from_278": all(abs(z - (-0.00005)) < 1e-7 for z in rest_zs) and max(rest_rots) == 0.0,
    "final_rest_root_z_min_278_288_m": min(rest_zs),
    "final_rest_root_z_max_278_288_m": max(rest_zs),
    "final_rest_foot_clearance_min_m": min(rest_clearances),
    "final_rest_foot_clearance_max_m": max(rest_clearances),
    "contact_samples_at": {str(f): contact_samples[f - 1] for f in (1, 145, 268, 270, 276, 277, 278, 283, 288)},
}
el_mat = bpy.data.materials["M_ELECTRODE_BRUSHED"]
el_nt = el_mat.node_tree
el_bsdf = next(n for n in el_nt.nodes if n.type == "BSDF_PRINCIPLED")
el_sockets = {}
for sock_name in ("Base Color", "Metallic", "Roughness", "Anisotropic", "Specular IOR Level", "Normal"):
    sock = el_bsdf.inputs[sock_name]
    val = sock.default_value
    if hasattr(val, "__len__"):
        val = [round(float(v), 6) for v in val]
    else:
        val = round(float(val), 6)
    el_sockets[sock_name] = {"value": val, "links": len(sock.links)}
report["electrode_uniform_finish"] = {
    "material": el_mat.name,
    "finish_property": el_mat.get("v2_finish"),
    "principled_inputs": el_sockets,
    "electrode_objects": {o.name: [m.name if m else None for m in o.data.materials] for o in electrode_objects},
    "all_four_meshes_share_same_material": len(electrode_objects) == 4 and all(
        [m.name if m else None for m in o.data.materials] == [el_mat.name] for o in electrode_objects),
    "all_optical_micro_links_removed": all(len(el_bsdf.inputs[k].links) == 0 for k in ("Roughness", "Normal")),
    "anisotropy_zero": abs(float(el_bsdf.inputs["Anisotropic"].default_value)) < 1e-7,
}
attached_report = {}
for name, rows in attached_in_root.items():
    # Float32 matrix inversion leaves sub-micron floating noise (~1e-8 m here).
    # Compare physical positions at micron resolution, and also publish the
    # measured raw spans so the tolerance is explicit rather than hidden.
    uniq = {(round(x, 6), round(y, 6), round(z, 6)) for _, x, y, z in rows}
    xs, ys, zs = zip(*(r[1:] for r in rows))
    spans = {"x": max(xs) - min(xs), "y": max(ys) - min(ys), "z": max(zs) - min(zs)}
    max_span = max(spans.values())
    attached_report[name] = {
        "frames_checked": len(rows), "distinct_positions_in_root_at_1um": len(uniq),
        "root_local_xyz_m": [round(sum(xs) / len(xs), 8), round(sum(ys) / len(ys), 8), round(sum(zs) / len(zs), 8)],
        "local_xyz_raw_span_m": {k: round(float(v), 12) for k, v in spans.items()},
        "local_z_span_m": spans["z"],
        "within_1um_fixed_to_root_all_frames": len(uniq) == 1 and max_span < 1e-6,
    }
report["attached_layer_rigidity"] = {
    "method": "root-inverse * evaluated part world matrix translation, all 288 evaluated frames",
    "physical_tolerance_m": 1e-6,
    "parts": attached_report,
    "all_eight_fixed_within_tolerance": all(v["within_1um_fixed_to_root_all_frames"] for v in attached_report.values()),
}
print("FINAL_AUDIT_JSON " + json.dumps(report, ensure_ascii=False))
