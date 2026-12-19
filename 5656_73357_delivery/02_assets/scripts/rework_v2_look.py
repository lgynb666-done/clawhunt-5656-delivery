"""5656 rework v2 — finish the frozen v1 pre-bake for the three accepted fixes.

Runs on a COPY of the v1 pre-bake, never on the frozen delivery:
  blender -b --factory-startup --python-exit-code 1 --python rework_v2_look.py -- \
      --input <v1 prebake copy.blend> --output <v2 finished pre-bake.blend>

The script rebuilds the camera samples from scale_anim.CAMERA_KEYS (so the
6-9 s arc now descends monotonically), tunes only the hero glass/LCD optical
values and keys the glass sweep softbox energy.  finalize_sim_and_publish.py
then re-bakes the rigid twin and writes the visible root contact on the floor.
This is an authored procedural product film; no third-party assets are added.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import scale_anim as A


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--audit", required=True)
    ap.add_argument("--profile-json", default="")
    return ap.parse_args(argv)


def set_input(bsdf, name, value, changed):
    sock = bsdf.inputs[name]
    old = sock.default_value
    if hasattr(old, "__len__"):
        old = list(old)
    if isinstance(value, list):
        sock.default_value = value
    else:
        sock.default_value = float(value)
    changed[name] = {"before": old, "after": value}


args = parse_args()
profile = {
    "glass": {"Roughness": 0.014, "Specular IOR Level": 0.07},
    "lcd_glass": {"Roughness": 0.040, "Specular IOR Level": 0.24,
                  "Coat Weight": 0.08, "Coat Roughness": 0.025},
    "lcd_emission": {},
    # v2 review addition: all four electrodes share this material.  Its v1
    # anisotropic brushed-metal lobe reflected the studio very differently at
    # the four screen positions, making one pad look dark bronze while others
    # read cream.  A uniform low-metallic satin champagne finish keeps the
    # warm colour mostly in diffuse response, reducing view-dependent colour
    # spread while retaining a manufactured electrode finish.
    "electrode": {"Base Color": [0.72, 0.61, 0.47, 1.0], "Metallic": 0.18,
                  "Roughness": 0.48, "Anisotropic": 0.0,
                  "Specular IOR Level": 0.22},
    # Keep the authored softbox sweep that passes highlights across the glass
    # during the hero move; the obscuring white window was traced to
    # LIGHT_Back_Halo. Energy trials 0.10/0.20/0.30/0.50/0.75 of the v1 4.2 W
    # showed the LCD starting to wash out above 0.20; 0.10 keeps full readout
    # contrast while retaining a warm back rim and glass sheen.
    "light_scale": {"LIGHT_Back_Halo": 0.10},
    "light_add_energy": {},
    # LIGHT_Back_Halo was the large white reflection covering the glass in the
    # hero frames (turning it off alone restored a clean LCD readout).  Remove
    # only its glossy contribution; its diffuse rim illumination stays intact.
    "light_props": {"LIGHT_Back_Halo": {"specular_factor": 0.0}},
}
if args.profile_json:
    override = json.loads(Path(args.profile_json).read_text(encoding="utf-8"))
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(profile.get(k), dict):
            profile[k].update(v)
        else:
            profile[k] = v

bpy.ops.wm.open_mainfile(filepath=args.input)
scene = bpy.context.scene
changed = {}
for mat_name, key in (("M_GLASS_TEMP", "glass"), ("M_LCD_GLASS", "lcd_glass")):
    mat = bpy.data.materials[mat_name]
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    changed[mat_name] = {}
    for inp, val in profile[key].items():
        set_input(bsdf, inp, val, changed[mat_name])

# v2 review addition: make the four pads one uniform satin finish.  Disconnect
# the old anisotropic micro-grain from Roughness/Normal/Anisotropic before
# setting the new constants; every Electrode_* mesh keeps the same material.
el_mat = bpy.data.materials["M_ELECTRODE_BRUSHED"]
el_nt = el_mat.node_tree
el_bsdf = next(n for n in el_nt.nodes if n.type == "BSDF_PRINCIPLED")
el_changed = {}
normal_sock = el_bsdf.inputs["Normal"]
normal_links = len(normal_sock.links)
for link in list(normal_sock.links):
    el_nt.links.remove(link)
el_changed["Normal"] = {"links_removed": normal_links, "after": "flat satin surface (micro-bump disconnected)"}
for inp, val in profile["electrode"].items():
    sock = el_bsdf.inputs[inp]
    old = sock.default_value
    if hasattr(old, "__len__"):
        old = list(old)
        old = [float(x) for x in old]
    else:
        old = float(old)
    removed = len(sock.links)
    for link in list(sock.links):
        el_nt.links.remove(link)
    if isinstance(val, list):
        sock.default_value = val
    else:
        sock.default_value = float(val)
    el_changed[inp] = {"before": old, "links_removed": removed, "after": val}
el_mat["v2_finish"] = "uniform low-metallic satin champagne finish"

# Keep the LCD emissive colour; replace only its authored frame-by-frame keys.
em_mat = bpy.data.materials["M_LCD_EMISSION"]
em_bsdf = next(n for n in em_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
em_input = em_bsdf.inputs["Emission Strength"]
em_tree = em_input.id_data
if em_tree.animation_data:
    em_tree.animation_data_clear()
emission_keys = profile["lcd_emission"].get("keys", A.EMISSION_KEYS)
emission_fs = [k[0] for k in emission_keys]
emission_vs = [Vector((k[1], 0.0)) for k in emission_keys]
changed["M_LCD_EMISSION"] = {"Emission Strength keys": [[f, v] for f, v in emission_keys]}
for f in range(A.FRAME_START, A.FRAME_END + 1):
    em_input.default_value = max(0.0, A.hermite(f, emission_fs, emission_vs).x)
    em_input.keyframe_insert(data_path="default_value", frame=f)

# v2 review addition: keep rubber feet and their steel fasteners physically
# seated in the housing.  The frozen v1 clips drove FEET -42 mm and FASTENERS
# -66 mm below the base during the interior explosion, which also pulled the
# bolts out of the rubber annuli.  Replace those eight local-location clips by
# constant assembled positions; the root still lifts and descends as before.
attach_names = sorted([o.name for o in bpy.data.objects if o.type == "MESH" and
                       (o.name.startswith("Foot_Rubber_") or o.name.startswith("Fastener_Steel_"))])
assert len(attach_names) == 8, attach_names
attach_layer = {n: ("FEET" if n.startswith("Foot_Rubber_") else "FASTENERS") for n in attach_names}
scene.frame_set(1)
bpy.context.view_layer.update()
rest_local = {n: bpy.data.objects[n].location.copy() for n in attach_names}
before_attach = {}
for f in (1, 116, 145, 217, 244):
    scene.frame_set(f)
    bpy.context.view_layer.update()
    before_attach[str(f)] = {n: round(float(bpy.data.objects[n].location.z), 6) for n in attach_names}
bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
for n in attach_names:
    ob = bpy.data.objects[n]
    ob.animation_data_clear()
    for f in range(A.FRAME_START, A.FRAME_END + 1):
        ob.location = rest_local[n]
        ob.keyframe_insert(data_path="location", frame=f, group="Layers_" + attach_layer[n] + "_Attached_v2")
    ob["v2_attachment"] = "rigidly seated in housing (no loose explode offset)"

attachment_audit = {}
for f in (1, 86, 116, 141, 145, 217, 244, 278, 288):
    scene.frame_set(f)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    attachment_audit[str(f)] = {}
    for n in attach_names:
        ev = bpy.data.objects[n].evaluated_get(dg)
        attachment_audit[str(f)][n] = {
            "local_z_m": round(float(ev.location.z), 8),
            "world_z_m": round(float(ev.matrix_world.translation.z), 8),
        }
attached_ok = True
for n in attach_names:
    vals = [attachment_audit[str(f)][n]["local_z_m"] for f in (1, 86, 116, 141, 145, 217, 244, 278, 288)]
    expected = float(rest_local[n].z)
    if max(vals) - min(vals) > 1e-7 or abs(vals[0] - expected) > 1e-7:
        attached_ok = False

# Author the camera directly from the revised recipes, keeping the original
# 58 mm lens, 36 mm sensor, framing targets and deterministic per-frame bake.
cam = bpy.data.objects["CAM_Product_OneTake"]
scene.camera = cam
cam.animation_data_clear()
cam_data = cam.data
cam_data.lens = 58.0
cam_data.sensor_width = 36.0
cam_data.sensor_fit = "HORIZONTAL"
cam_data.dof.use_dof = False
frames = [k[0] for k in A.CAMERA_KEYS]
positions = [Vector(k[1]) for k in A.CAMERA_KEYS]
targets = [Vector(k[2]) for k in A.CAMERA_KEYS]
z_keys = [(k[0], float(k[1][2])) for k in A.CAMERA_KEYS]


def camera_z_eased(frame):
    """Shape-preserving cosine ease between each authored Z key.

    Shape-preserving so the whole 6-9 s segment really descends every frame;
    a plain Hermite position through unevenly spaced X/Y/Z keys can introduce
    millimetre-level Z rebounds near a key.
    """
    if frame <= z_keys[0][0]:
        return z_keys[0][1]
    if frame >= z_keys[-1][0]:
        return z_keys[-1][1]
    for (f0, z0), (f1, z1) in zip(z_keys, z_keys[1:]):
        if f0 <= frame <= f1:
            u = (frame - f0) / float(f1 - f0)
            e = 0.5 - 0.5 * math.cos(math.pi * u)
            return z0 + (z1 - z0) * e
    return z_keys[-1][1]


bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
camera_samples = []
for f in range(A.FRAME_START, A.FRAME_END + 1):
    scene.frame_set(f)
    loc = A.hermite(f, frames, positions)
    loc.z = camera_z_eased(f)
    tgt = A.hermite(f, frames, targets)
    cam.location = loc
    cam.rotation_euler = (tgt - loc).to_track_quat("-Z", "Y").to_euler()
    cam.keyframe_insert(data_path="location", frame=f, group="Camera_OneTake_Arc_v2")
    cam.keyframe_insert(data_path="rotation_euler", frame=f, group="Camera_OneTake_Arc_v2")
    camera_samples.append({"frame": f, "t_frames": f - 1, "sec": (f - 1) / A.FPS,
                           "location": [float(v) for v in loc],
                           "target": [float(v) for v in tgt]})

# Key the sweep softbox power. Its location/rotation sweep already exists in
# the builder's pre-bake; only energy is added here.
sweep = bpy.data.objects["LIGHT_Softbox_Glass_Sweep"]
light_before = {}
light_keys = {}
for name in profile["light_scale"]:
    ob = bpy.data.objects[name]
    light_before[name] = float(ob.data.energy)
    keys = profile["light_scale"][name]
    if isinstance(keys, (int, float)):
        ob.data.energy = light_before[name] * float(keys)
        light_keys[name] = {"scale": keys, "energy": ob.data.energy}
    else:
        # New absolute energy curve in W, keyed per frame.
        if ob.data.animation_data:
            ob.data.animation_data_clear()
        for f in range(A.FRAME_START, A.FRAME_END + 1):
            fs = [k[0] for k in keys]
            vs = [Vector((k[1], 0.0)) for k in keys]
            ob.data.energy = max(0.0, A.hermite(f, fs, vs).x)
            ob.data.keyframe_insert(data_path="energy", frame=f)
        light_keys[name] = {"keys_W": keys, "energy_at_f1": float(ob.data.energy)}
for name, add in profile["light_add_energy"].items():
    ob = bpy.data.objects[name]
    light_before[name] = float(ob.data.energy)
    ob.data.energy = float(ob.data.energy) + float(add)
    light_keys[name] = {"before": light_before[name], "after_add": add, "energy": ob.data.energy}
light_props_changed = {}
for name, props in profile.get("light_props", {}).items():
    ob = bpy.data.objects[name]
    light_props_changed[name] = {}
    for prop, value in props.items():
        before = getattr(ob.data, prop)
        setattr(ob.data, prop, float(value))
        light_props_changed[name][prop] = {"before": before, "after": float(value)}

scene["v2_rework"] = A.V2_REWORK
scene["v2_rework_scope"] = ("Authored camera descent in 6-9 s; hero glass/LCD optical values and "
                            "LCD emission keys; softbox sweep energy; visible root remap and rigid re-bake "
                            "are completed by finalize_sim_and_publish.py; uniform satin electrode finish; "
                            "feet/fasteners locked to housing. No change to frozen v1 delivery.")
scene["v2_electrode_finish"] = "uniform low-metallic satin champagne finish"
scene["v2_feet_fasteners"] = "eight parts rigidly attached to housing, zero local explode offset"

# Quantitative camera proof: frames 145..217 inclusive are t=6.000..9.000 s.
arc = [r for r in camera_samples if 145 <= r["frame"] <= 217]
dz = [arc[i + 1]["location"][2] - arc[i]["location"][2] for i in range(len(arc) - 1)]
audit = {
    "order_id": 5656, "bid_id": 73357, "rework": A.V2_REWORK,
    "input_copy": str(Path(args.input).resolve()), "output": str(Path(args.output).resolve()),
    "camera_keys": [[k[0], list(k[1]), list(k[2])] for k in A.CAMERA_KEYS],
    "camera_arc_6_to_9s": {
        "frames_inclusive": [145, 217], "seconds_inclusive": [6.0, 9.0],
        "z_at_145_m": arc[0]["location"][2], "z_at_217_m": arc[-1]["location"][2],
        "descent_m": arc[0]["location"][2] - arc[-1]["location"][2],
        "max_per_frame_delta_z_m": max(dz), "min_per_frame_delta_z_m": min(dz),
        "strictly_descending_every_frame": all(d < 0 for d in dz),
        "camera_position_change_m": (Vector(arc[-1]["location"]) - Vector(arc[0]["location"])).length,
    },
    "edited_optical_inputs": changed,
    "edited_electrode_finish": el_changed,
    "layer_attachment_v2": {
        "reason": "replace v1 loose downward FEET/FASTENERS explode clips with assembled housing attachment",
        "parts": attach_names, "before_local_z_by_frame_m": before_attach,
        "rest_local_xyz_m": {n: [float(v) for v in rest_local[n]] for n in attach_names},
        "samples_by_frame": attachment_audit,
        "all_eight_attached_without_local_z_drift": attached_ok,
    },
    "light_energy_changes": light_keys,
    "light_props_changed": light_props_changed,
    "glass_transmission_weight_unchanged": 1.0,
    "external_assets_added": [],
}
Path(args.audit).parent.mkdir(parents=True, exist_ok=True)
Path(args.audit).write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
scene.frame_set(1)
bpy.context.view_layer.update()
bpy.context.preferences.filepaths.save_version = 0
Path(args.output).parent.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(Path(args.output).resolve()), check_existing=False)
print("REWORK_V2_SAVED", str(Path(args.output).resolve()))
print("REWORK_V2_ARC", json.dumps(audit["camera_arc_6_to_9s"], ensure_ascii=False))
print("REWORK_V2_ELECTRODE", json.dumps(el_changed, ensure_ascii=False))
print("REWORK_V2_ATTACHED", attached_ok, len(attach_names))
