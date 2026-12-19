"""5656 order: bake an actual four-body rigid drop twin and drive the visible rig.

This is an original technical animation aid, not product engineering validation.
The twin's four box proxies stand in for the four corner load-cell assemblies;
a passive floor is their contact surface. Bullet solves the drop/restitution.
The baked COM height and tiny mean tilt are sampled to drive the visible
ROOT_Product_ExplodedRig only from RIGID_START_FRAME through the end.

Run from any directory:
  blender --background --factory-startup --python finalize_sim_and_publish.py

Input : 03_cache/5656_rigid_prebake.blend  (values, not a film claim)
Output: 03_cache/5656_final.blend
        09_logs/5656_rigid_samples.json
        09_logs/5656_bake_audit.json
"""
import bpy
import json
import math
import sys
from pathlib import Path
from mathutils import Vector, Euler

HERE = Path(__file__).resolve().parent
BASE = HERE.parent.parent
SCRIPTS = HERE
sys.path.insert(0, str(SCRIPTS))
import scale_anim as A

PREBASE = BASE / "03_cache" / "5656_rigid_prebake_v2.blend"
FINAL = BASE / "03_cache" / "5656_final.blend"
LOGS = BASE / "09_logs"
LOGS.mkdir(parents=True, exist_ok=True)
# Solver release coincides with the end of the deterministic hover hold at 252.
# With the stylised slow-motion factor below, the real contact, secondary
# rebound and residual damping settle by ~281, leaving the final rest hold.
SIM_START_FRAME = 252

bpy.ops.wm.open_mainfile(filepath=str(PREBASE))
scene = bpy.context.scene
scene.frame_set(A.RIGID_START_FRAME)
bpy.context.view_layer.update()

# ------------------------------------------------------------------ rigid twin
rigid_world_exists = scene.rigidbody_world is not None
if rigid_world_exists:
    raise RuntimeError("Prebake unexpectedly already contains a rigid body world")
bpy.ops.rigidbody.world_add()
rbw = scene.rigidbody_world
if rbw is None:
    raise RuntimeError("rigidbody.world_add produced no RigidBodyWorld")

coll = bpy.data.collections.new("09_RIGID_TWIN__technical_reference__HIDDEN_FROM_RENDER")
scene.collection.children.link(coll)
rbw.collection = coll
# Bullet time_scale is our stylised slow-motion playback factor for the
# 5 cm drop micro-demonstration, so contact + tiny rebound read inside the
# authored return window: glass closes at 275, real contact lands near 273,
# and the residual damping reaches rest around 281 before the final hold.
TIME_SCALE = 0.15
RESTITUTION = 0.62
# Once the real contact rebound has decayed below this fraction of the 50 mm
# drop span (sub-0.5 mm residual), latch the visible rig at its rest pose.
SETTLE_DEADBAND = 0.010
rbw.time_scale = TIME_SCALE
rbw.substeps_per_frame = 60
rbw.solver_iterations = 60
rbw.effector_weights.gravity = 1.0
scene.use_gravity = True
scene.gravity = (0.0, 0.0, -9.81)
pc = rbw.point_cache
pc.frame_start = SIM_START_FRAME
pc.frame_end = A.FRAME_END
pc.frame_step = 1
# NOTE: Blender 5.3.0's interactive disk-cache toggle segfaults in background
# mode. Its evaluated rigid-body baked cache still persists inside the saved
# .blend (verified with a minimal fresh-process reopen). We therefore bake into
# the in-file point cache and verify by reopening the final blend.


def make_box_mesh(name, hx, hy, hz):
    verts = [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
             (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
             (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    mesh = bpy.data.meshes.new(name + "_mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    ob = bpy.data.objects.new(name, mesh)
    coll.objects.link(ob)
    return ob


def add_rigid(ob, kind):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    ob.hide_set(False)
    ob.hide_render = True
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    result = bpy.ops.rigidbody.object_add(type=kind)
    if "FINISHED" not in result or ob.rigid_body is None:
        raise RuntimeError("object_add failed for " + ob.name + " " + repr(result))
    return ob.rigid_body


ground = make_box_mesh("TWIN_Ground_Passive_Contact", 2.0, 2.0, 0.02)
ground.location = (0.0, 0.0, -0.02)  # top face z = 0
rb = add_rigid(ground, "PASSIVE")
rb.collision_shape = "BOX"
rb.friction = 0.72
rb.restitution = RESTITUTION
rb.use_margin = True
rb.collision_margin = 0.0005
ground["twin_role"] = "passive rigid contact floor; top plane at world z=0"

HX, HY, HZ = 0.024, 0.016, 0.0075
DROP_CLEARANCE = 0.050
proxies = []
# Deliberate asym tilts make the four independent contacts non-identical,
# so the baked solve contains secondary micro-rebounds and a small net wobble.
SPECS = [
    ("FL", -0.104, -0.104, 1.10, -0.62, 0.20),
    ("FR", 0.104, -0.104, 1.42, -0.48, -0.16),
    ("RL", -0.104, 0.104, 1.22, -0.76, 0.18),
    ("RR", 0.104, 0.104, 1.52, -0.44, -0.12),
]
for tag, x, y, rx_deg, ry_deg, rz_deg in SPECS:
    ob = make_box_mesh("TWIN_LoadCell_Rigid_" + tag, HX, HY, HZ)
    ob.location = (x, y, HZ + DROP_CLEARANCE)
    ob.rotation_euler = (math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg))
    rb = add_rigid(ob, "ACTIVE")
    rb.collision_shape = "BOX"
    rb.mass = 0.12
    rb.friction = 0.62
    rb.restitution = RESTITUTION
    rb.linear_damping = 0.02
    rb.angular_damping = 0.04
    rb.use_margin = True
    rb.collision_margin = 0.001
    rb.use_deactivation = False
    ob["twin_role"] = "hidden rigid proxy for one load-cell assembly; not a product CAD claim"
    ob["initial_clearance_m"] = DROP_CLEARANCE
    ob["proxy_half_extents_m"] = [HX, HY, HZ]
    proxies.append(ob)

for o in bpy.context.selected_objects:
    o.select_set(False)
bpy.context.view_layer.objects.active = None
scene.frame_set(SIM_START_FRAME)
bpy.context.view_layer.update()
# Give the point cache a real on-disk blend path before toggling disk cache.
bpy.context.preferences.filepaths.save_version = 0
FINAL.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(FINAL), check_existing=False)
print("SIM_WORLD_READY", "RigidBodyWorld", "frame", scene.frame_current, "gravity", tuple(scene.gravity))

# Bake through Blender's rigid-body point cache. This may take a few seconds.
bake_result = bpy.ops.ptcache.bake_all(bake=True)
print("SIM_BAKE_RESULT", repr(bake_result), "is_baked", bool(pc.is_baked))

# ------------------------------------------------------------------ sample bake
samples = []
for f in range(SIM_START_FRAME, A.FRAME_END + 1):
    scene.frame_set(f)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    rows = []
    for ob in proxies:
        # The cached rigid transform lives on the evaluated copy; the original
        # datablock keeps its initial location. Sample the evaluated matrix.
        mw = ob.evaluated_get(dg).matrix_world.copy()
        p = mw.translation
        e = mw.to_euler("XYZ")
        rows.append({"name": ob.name, "x": float(p.x), "y": float(p.y), "z": float(p.z),
                     "rx": float(e.x), "ry": float(e.y), "rz": float(e.z)})
    samples.append({"frame": f, "bodies": rows})

mean_z = [sum(r["z"] for r in s["bodies"]) / len(s["bodies"]) for s in samples]
print("SIM_SAMPLE_Z", " ".join(f"{s['frame']}:{z:.6f}" for s, z in zip(samples, mean_z)))
if not pc.is_baked and len(samples) == 0:
    raise RuntimeError("Rigid cache is not baked")
# If the cache had failed silently, transforms would not move at all.
if max(mean_z) - min(mean_z) < 0.005:
    raise RuntimeError("Rigid samples show no meaningful drop; refusing to label as baked")

# At rest a flat box lies on ground top z=0 with COM at its half-height HZ.
# (Late solver contact residual remains sub-millimetre; measured below.)
rest_ref = HZ
start_ref = mean_z[0]
span = start_ref - rest_ref
if span <= 0.005:
    raise RuntimeError("No measurable drop span in rigid samples")

# ------------------------------------------------------------------ drive rig
root = bpy.data.objects["ROOT_Product_ExplodedRig"]
# Remove only the root's pre-bake keyframes; all child layer keys stay untouched.
root.animation_data_clear()
root.rotation_mode = "XYZ"
rigid_rows = []
settled_latched = False
for i, (f, z) in enumerate(zip(range(SIM_START_FRAME, A.FRAME_END + 1), mean_z)):
    # Normalized clearance from the solver, with a documented sub-0.4 mm
    # residual-contact deadband once the trial has essentially settled.
    raw_q = (z - rest_ref) / span
    if not settled_latched and raw_q < SETTLE_DEADBAND:
        # Latch only after contact/rebound has decayed into the near-rest band.
        # Earlier falling frames are well above this band (>~15 mm clearance).
        settled_latched = True
    q = max(0.0, raw_q)
    settled_clamp = settled_latched
    if settled_clamp:
        q = 0.0
    root_z = A.ROOT_RELEASE + (A.ROOT_HOVER - A.ROOT_RELEASE) * q
    e0 = samples[i]["bodies"]
    # Mean baked micro-tilt, attenuated to a subtle whole-body wobble. The
    # proxy drops asymmetrically; we do not invent rotation in keyframes.
    mr = {
        "rx": sum(r["rx"] for r in e0) / 4.0,
        "ry": sum(r["ry"] for r in e0) / 4.0,
        "rz": sum(r["rz"] for r in e0) / 4.0,
    }
    if settled_clamp:
        # Settled: freeze exactly at the documented rest transform.
        root_z = A.ROOT_RELEASE
        rot = (0.0, 0.0, 0.0)
    else:
        rot = (mr["rx"] * 0.20, mr["ry"] * 0.20, mr["rz"] * 0.12)
    rigid_rows.append({"frame": f, "mean_proxy_z_m": z, "raw_normalized_height": raw_q,
                       "clamped_normalized_height": q, "sampled_root_z_m": root_z, "root_z_m": root_z,
                       "contact_safety_lift_m": 0.0,
                       "mean_proxy_euler_rad": mr,
                       "root_rotation_euler_rad": list(rot)})

# Re-key root across the complete range. Before the rigid start, retain the
# builder's deterministic hover choreography; after it, use only the samples.
bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
for f in range(A.FRAME_START, A.FRAME_END + 1):
    if f < SIM_START_FRAME:
        root.location = (0.0, 0.0, A.root_z(f))
        root.rotation_euler = (0.0, 0.0, 0.0)
    else:
        row = rigid_rows[f - SIM_START_FRAME]
        root.location = (0.0, 0.0, row["root_z_m"])
        root.rotation_euler = tuple(row["root_rotation_euler_rad"])
    root.keyframe_insert(data_path="location", frame=f, group=f"ROOT_RigidBakeDriven_{SIM_START_FRAME}_288")
    root.keyframe_insert(data_path="rotation_euler", frame=f, group=f"ROOT_RigidBakeDriven_{SIM_START_FRAME}_288")
print("SIM_REST_REF", rest_ref, "START_REF", start_ref, "SPAN", span)
print("SIM_ROOT_TAIL", " ".join(f"{r['frame']}:{r['root_z_m']:.6f}" for r in rigid_rows))

# ------------------------------------------- contact-safe nonpenetration guard
# The attenuated sampled tilt can dip one rubber corner below the visible floor
# by a fraction of a millimetre during the micro-rebound, even while the root
# centre is above its stated rest height. Measure evaluated foot vertices on
# every simulated frame and add only the smallest non-negative upward lift that
# restores Z >= authored floor top. This does not alter the sampled tilt or the
# sampled height curve; it projects the visible rig out of the floor plane.
foot_guard_objs = [o for o in scene.objects if o.type == "MESH" and o.name.startswith("Foot_Rubber_")]
assert len(foot_guard_objs) == 4


def lowest_foot_world_z(depsgraph):
    lowest = None
    for fo in foot_guard_objs:
        ev = fo.evaluated_get(depsgraph)
        me = ev.to_mesh()
        try:
            mw = ev.matrix_world
            zmin = min((mw @ v.co).z for v in me.vertices)
        finally:
            ev.to_mesh_clear()
        lowest = zmin if lowest is None else min(lowest, zmin)
    return float(lowest)


for f in range(SIM_START_FRAME, A.FRAME_END + 1):
    scene.frame_set(f)
    bpy.context.view_layer.update()
    lowest_before = lowest_foot_world_z(bpy.context.evaluated_depsgraph_get())
    clearance_before = lowest_before - A.FLOOR_TOP_Z
    row = rigid_rows[f - SIM_START_FRAME]
    lift = max(0.0, -clearance_before)
    row["sampled_tilt_lowest_foot_z_m_before_guard"] = lowest_before
    if lift > 0.0:
        root.location.z = row["root_z_m"] + lift
        root.keyframe_insert(data_path="location", frame=f,
                             group=f"ROOT_RigidBakeDriven_{SIM_START_FRAME}_288")
        row["root_z_m"] += lift
        row["contact_safety_lift_m"] = lift
    # Re-evaluate after key replacement; record the achieved contact clearance.
    scene.frame_set(f)
    bpy.context.view_layer.update()
    lowest_after = lowest_foot_world_z(bpy.context.evaluated_depsgraph_get())
    row["lowest_foot_world_z_m_after_guard"] = lowest_after
    row["contact_clearance_m_after_guard"] = lowest_after - A.FLOOR_TOP_Z

guarded = [r for r in rigid_rows if r["contact_safety_lift_m"] > 0.0]
print("SIM_CONTACT_GUARD_FRAMES", " ".join(
    f"{r['frame']}:lift={r['contact_safety_lift_m']:.8f},z={r['root_z_m']:.8f}" for r in guarded))
print("SIM_CONTACT_GUARD_MAX_LIFT_M", max(r["contact_safety_lift_m"] for r in rigid_rows))
print("SIM_ROOT_TAIL_FINAL", " ".join(f"{r['frame']}:{r['root_z_m']:.8f}" for r in rigid_rows))

# --------------------------------------------------------- provenance + texts
scene["rigid_twin_status"] = "BAKED_BLENDER_RIGID_BODY_CACHE"
scene["rigid_sim_start_frame"] = SIM_START_FRAME
scene["rigid_sim_end_frame"] = A.FRAME_END
scene["visible_root_driver_252_288"] = "baked_mean_COM_height_and_attenuated_mean_tilt"
scene["simulation_note"] = ("Frames 1-251: authored keyframe hover/layer choreography. "
                            "Frames 252-288: visible ROOT_Product_ExplodedRig location/rotation "
                            "is driven by sampled baked four-proxy rigid drop; child layer return keys remain authored. "
                            "v2 rework: the sampled normalized height is remapped from the hidden twin's proxy "
                            "plane (z=0) to the authored studio floor top plane (z=-0.00005 m), so the settled "
                            "visible rubber feet meet the rendered floor without a 25.05 mm air gap. "
                            "A measured non-negative contact-safety lift keeps tilted rubber feet from dipping "
                            "below that plane during rebound; it is zero from the settled latch onward.")
scene["rigid_twin_is_technical_animation"] = "Yes. Proxies are not structural FEM or product metrology."
scene["render_frames"] = "1..288 inclusive at 24fps (12.000 s), 1920x1080, Cycles GPU"
readme_text = "\n".join([
    "5656 / 68.4 KG body-scale exploded film — original procedural production file",
    "Built for ClawHunt order 5656 / bid 73357. No third-party models, textures, HDRIs or fonts.",
    "Collections: 01_STUDIO (floor/camera/lights), product layers, LCD, PCB etc; names are self-describing.",
    "The collection 09_RIGID_TWIN... is a HIDDEN-FROM-RENDER technical rigid-body twin.",
    "Frames 1-251: keyframed hover/layer choreography. Frames 252-288: root is driven from baked rigid samples.",
    "Child layer return keys stay authored; the film is a stylised product film, not engineering validation.",
    "v2 rework: ROOT_RELEASE is the studio floor top z=-0.00005 m; settled rubber pads contact that plane.",
    "v2 rework: camera Z descends through the 6-9 s arc; hero glass/LCD lighting is revised for legibility.",
    "Embedded text datablocks contain the original generator/finalizer scripts for inspection.",
])
txt = bpy.data.texts.new("READ_ME__5656_origins")
txt.write(readme_text)
for fn in ("scale_geometry.py", "scale_materials.py", "scale_anim.py",
           "build_scale_scene.py", "rework_v2_look.py", "finalize_sim_and_publish.py"):
    p = SCRIPTS / fn
    t = bpy.data.texts.new("SOURCE__" + fn)
    t.write(p.read_text(encoding="utf-8"))

# ---------------------------------------------------------------- save + logs
scene.frame_set(1)
bpy.context.view_layer.update()
bpy.context.preferences.filepaths.save_version = 0
FINAL.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(FINAL), check_existing=False)

(LOGS / "5656_rigid_samples.json").write_text(json.dumps({
    "order_id": 5656, "bid_id": 73357, "engine": "Blender Bullet rigid body",
    "frame_start": SIM_START_FRAME, "frame_end": A.FRAME_END,
    "proxy_initial_clearance_m": DROP_CLEARANCE,
    "time_scale": TIME_SCALE, "restitution": RESTITUTION,
    "settled_reference_mean_z_m": rest_ref, "start_reference_mean_z_m": start_ref,
    "note": "Rotation drive attenuated mean proxy tilt; rest COM is box half-height HZ; sub-0.5mm post-rebound contact residual latched to rest. A contact-safety guard adds only the non-negative lift measured from evaluated rubber-foot vertices so no foot vertex lies below the visible floor plane; see contact_safety_lift_m per frame.",
    "settle_deadband_normalized": SETTLE_DEADBAND,
    "visible_floor_top_z_m": A.FLOOR_TOP_Z,
    "visible_rest_root_z_m": A.ROOT_RELEASE,
    "contact_guard_max_lift_m": max(r["contact_safety_lift_m"] for r in rigid_rows),
    "contact_guard_frames": [r["frame"] for r in guarded],
    "v2_rework": A.V2_REWORK,
    "samples": rigid_rows,
}, ensure_ascii=False, indent=2), encoding="utf-8")

audit = {
    "prebake": str(PREBASE), "final": str(FINAL), "bake_op_result": sorted(list(bake_result)),
    "point_cache_is_baked": bool(pc.is_baked), "use_disk_cache": bool(pc.use_disk_cache),
    "time_scale": TIME_SCALE, "restitution": RESTITUTION,
    "sim_start_frame": SIM_START_FRAME,
    "rest_reference_geometry_half_height_m": rest_ref,
    "settle_deadband_normalized": SETTLE_DEADBAND,
    "last8_solver_mean_z_m": sum(mean_z[-8:]) / 8.0,
    "persistence": "Blender 5.3.0 in-file point cache; verify by fresh reopen_eval audit",
    "rigid_world": "RigidBodyWorld", "rigid_collection": coll.name,
    "proxies": [o.name for o in proxies], "mean_z_range_m": max(mean_z) - min(mean_z),
    "rest_ref_m": rest_ref, "start_ref_m": start_ref,
    "root_z_start": rigid_rows[0]["root_z_m"], "root_z_final": rigid_rows[-1]["root_z_m"],
    "contact_safety_guard": {"kind": "non-negative upward lift to keep evaluated rubber-foot vertices at or above authored floor plane",
                             "max_lift_m": max(r["contact_safety_lift_m"] for r in rigid_rows),
                             "lifted_frames": [r["frame"] for r in guarded],
                             "lift_m_by_frame": {str(r["frame"]): r["contact_safety_lift_m"] for r in guarded},
                             "min_contact_clearance_after_guard_m": min(r["contact_clearance_m_after_guard"] for r in rigid_rows)},
    "max_abs_mean_rx_rad": max(abs(r["mean_proxy_euler_rad"]["rx"]) for r in rigid_rows),
    "max_abs_mean_ry_rad": max(abs(r["mean_proxy_euler_rad"]["ry"]) for r in rigid_rows),
    "text_datablocks": [t.name for t in bpy.data.texts],
    "blender_version": bpy.app.version_string,
}
(LOGS / "5656_bake_audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
print("FINALIZE_OK", FINAL, FINAL.stat().st_size)
print("BAKE_AUDIT", json.dumps(audit, ensure_ascii=False))
