"""Build the editable original 5656 product film scene.

Run:
  blender.exe --background --factory-startup --python build_scale_scene.py
The script creates the complete procedural asset, animation, studio and
camera, writes a pre-bake blend for the rigid-body pass, and emits a build
report. No external models, textures, fonts, HDRIs or add-ons are loaded.
"""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import scale_geometry as G       # noqa: E402
import scale_materials as M      # noqa: E402
import scale_anim as A           # noqa: E402

BASE = HERE.parents[1]
BUILD_BLEND = BASE / "03_cache" / "5656_rigid_prebake.blend"
BUILD_REPORT = BASE / "09_logs" / "build_report_5656_v1.json"

LAYER_OBJECTS = {k: [] for k in A.LAYER_OFFSETS}


def owner(ob, layer):
    ob["explode_layer"] = layer
    ob["asset_origin"] = "procedural_original_5656_v1"
    LAYER_OBJECTS[layer].append(ob.name)
    return ob


def make_collection(scene, name, parent=None):
    c = bpy.data.collections.new(name)
    (parent.children if parent else scene.collection.children).link(c)
    return c


def add_solid_materials_to_report(mats):
    return {key: mat.name for key, mat in mats.items()}


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "SHOT_5656_SCALE_EXPLODED"
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.unit_settings.length_unit = "MILLIMETERS"
    scene.frame_start = A.FRAME_START
    scene.frame_end = A.FRAME_END
    scene.render.fps = A.FPS
    scene.render.fps_base = 1.0

    mats = M.make_materials()
    root_coll = make_collection(scene, "00_ASSEMBLY")
    c_glass = make_collection(scene, "01_GLASS")
    c_elec = make_collection(scene, "02_ELECTRODES")
    c_lcd = make_collection(scene, "03_LCD_CONTROL")
    c_pcb = make_collection(scene, "04_PCB_MCU")
    c_sens = make_collection(scene, "05_LOAD_CELLS")
    c_house = make_collection(scene, "06_ABS_HOUSING")
    c_feet = make_collection(scene, "07_FEET_FASTENERS")
    c_studio = make_collection(scene, "90_STUDIO")
    c_light = make_collection(scene, "91_LIGHTING")
    c_cam = make_collection(scene, "92_CAMERA")
    make_collection(scene, "93_RIGID_SIM_TWIN")

    root = bpy.data.objects.new("ROOT_Product_ExplodedRig", None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.04
    root_coll.objects.link(root)
    root["asset_origin"] = "procedural_original_5656_v1"
    root["rig_role"] = "single product parent; Z keys drive hover/release"

    # ---------------------------------------------------------------- housing
    owner(G.make_cup_tray(
        "Housing_ABS_Lower", 0.300, 0.300, 0.040, 0.268, 0.268, 0.026,
        0.008, 0.014, 0.030, mats["abs"], c_house, n=16,
        bevel=0.0018, segments=3), "HOUSING")

    # ------------------------------------------------------------------ glass
    owner(G.make_ring_band(
        "Gasket_Perimeter_Seal", 0.298, 0.298, 0.039, 0.270, 0.270, 0.025,
        0.0300, 0.0310, mats["gasket"], c_glass, n=18, bevel=0.00035,
        segments=2), "GLASS")
    owner(G.make_rounded_slab(
        "Glass_Tempered_Top", 0.300, 0.300, 0.004, 0.040,
        (0.0, 0.0, 0.0330), mats["glass"], c_glass, bevel=0.0010,
        segments=4, n=18, weighted=False), "GLASS")

    # ------------------------------------------------------------- electrodes
    electrode_positions = {
        "01_FL": (-0.101, -0.076), "02_FR": (0.101, -0.076),
        "03_RL": (-0.101, 0.076), "04_RR": (0.101, 0.076),
    }
    for tag, (x, y) in electrode_positions.items():
        owner(G.make_rounded_slab(
            "Electrode_" + tag, 0.054, 0.102, 0.0009, 0.027,
            (x, y, 0.02995), mats["electrode"], c_elec, bevel=0.00035,
            segments=3, n=14), "ELECTRODES")

    # -------------------------------------------------------- LCD + controls
    owner(G.make_rounded_slab(
        "LCD_Carrier", 0.130, 0.056, 0.0020, 0.008, (0.0, 0.006, 0.0256),
        mats["graphite"], c_lcd, bevel=0.0005, segments=3, n=14), "LCD")
    owner(G.make_rounded_slab(
        "LCD_Panel", 0.118, 0.042, 0.0016, 0.0055, (0.0, 0.007, 0.0274),
        mats["lcd_glass"], c_lcd, bevel=0.00035, segments=3, n=14), "LCD")

    panel_top = 0.0282
    gfx_z0, gfx_z1 = panel_top + 0.00006, panel_top + 0.00022
    dig_cy = 0.007
    boxes_digits = []

    def digit_boxes(cx, cy, mask, W=0.016, H=0.028, t=0.0030, gap=0.00038):
        hw, hh = W / 2, H / 2
        hx0, hx1 = cx - hw + t * 0.35, cx + hw - t * 0.35
        h_seg = {
            "a": (hx0, hx1, cy + hh - t / 2, cy + hh),
            "g": (hx0, hx1, cy - t / 2, cy + t / 2),
            "d": (hx0, hx1, cy - hh, cy - hh + t),
        }
        for seg in "agd":
            if seg in mask:
                x0, x1, y0, y1 = h_seg[seg]
                boxes_digits.append((x0, x1, y0, y1, gfx_z0, gfx_z1))
        uy0, uy1 = cy + t / 2 + gap, cy + hh - t - gap
        ly0, ly1 = cy - hh + t + gap, cy - t / 2 - gap
        lx0, lx1 = cx - hw, cx - hw + t
        rx0, rx1 = cx + hw - t, cx + hw
        for seg, (x0, x1, y0, y1) in {
            "f": (lx0, lx1, uy0, uy1), "b": (rx0, rx1, uy0, uy1),
            "e": (lx0, lx1, ly0, ly1), "c": (rx0, rx1, ly0, ly1),
        }.items():
            if seg in mask:
                boxes_digits.append((x0, x1, y0, y1, gfx_z0, gfx_z1))

    digit_boxes(-0.043, dig_cy, "acdefg")            # 6
    digit_boxes(-0.024, dig_cy, "abcdefg")           # 8
    digit_boxes(0.005, dig_cy, "bcfg")               # 4
    gfx_mid = (gfx_z0 + gfx_z1) / 2
    owner(G.boxes_mesh(
        "LCD_Digits_68_4", boxes_digits, mats["lcd_emission"], c_lcd,
        origin=(0.0, 0.0, gfx_mid)), "LCD")
    owner(G.make_cylinder(
        "LCD_Decimal_Point", 0.00175, 0.00015,
        (-0.0075, 0.007, gfx_mid + 0.00002), mats["lcd_emission"], c_lcd,
        vertices=32, bevel=0.0), "LCD")

    # Original hand-defined 5x7 dot-matrix glyphs for "KG".
    glyphs = {
        "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
        "G": ["01110", "10001", "10000", "10000", "10011", "10001", "01110"],
    }
    pitch, lit, edge = 0.0022, 0.00168, 0.00026
    letter_gap = 0.0024
    glyph_w = 5 * pitch
    total_w = 2 * glyph_w + letter_gap
    unit_x0 = 0.040 - total_w / 2
    unit_top_y = 0.001 + 7 * pitch / 2
    boxes_kg = []
    for gi, ch in enumerate("KG"):
        gx = unit_x0 + gi * (glyph_w + letter_gap)
        for r, row in enumerate(glyphs[ch]):
            for col, bit in enumerate(row):
                if bit == "1":
                    xc = gx + (col + 0.5) * pitch
                    yc = unit_top_y - (r + 0.5) * pitch
                    boxes_kg.append((xc - lit / 2, xc + lit / 2,
                                     yc - lit / 2, yc + lit / 2,
                                     gfx_z0, gfx_z1))
    owner(G.boxes_mesh(
        "LCD_Unit_KG_Pixels", boxes_kg, mats["lcd_emission"], c_lcd,
        origin=(0.0, 0.0, gfx_mid)), "LCD")

    owner(G.make_rounded_slab(
        "CTRL_Touch_Bar", 0.092, 0.016, 0.0018, 0.006, (0.0, -0.047, 0.0255),
        mats["lcd_glass"], c_lcd, bevel=0.00055, segments=3, n=12), "LCD")
    for idx, bx in enumerate((-0.027, 0.0, 0.027), 1):
        owner(G.make_cylinder(
            f"CTRL_Button_{idx:02d}", 0.0058, 0.0014, (bx, -0.047, 0.0271),
            mats["button"], c_lcd, vertices=48, bevel=0.00048, segments=3),
            "LCD")

    # -------------------------------------------------------------------- PCB
    owner(G.make_rounded_slab(
        "PCB_Board", 0.234, 0.234, 0.0016, 0.018, (0.0, 0.0, 0.0208),
        mats["pcb"], c_pcb, bevel=0.00045, segments=3, n=14), "PCB")
    for tag, sx, sy in (("FL", -1, -1), ("FR", 1, -1), ("RL", -1, 1), ("RR", 1, 1)):
        owner(G.make_cylinder(
            "PCB_Standoff_" + tag, 0.0042, 0.0060,
            (sx * 0.087, sy * 0.087, 0.0170), mats["brass"], c_pcb,
            vertices=28, bevel=0.00035, segments=2), "PCB")

    ztr = 0.02160 + 0.00016
    routes = [
        [(-.036, .024), (-.046, .024), (-.056, .034), (-.080, .034), (-.090, .044), (-.103, .044)],
        [(-.036, .020), (-.044, .020), (-.054, .030), (-.060, .030), (-.070, .040), (-.075, .040), (-.085, .050), (-.100, .050)],
        [(-.036, .017), (-.046, .017), (-.055, .008), (-.070, .008), (-.082, -.004), (-.100, -.004), (-.106, -.010)],
        [(-.036, .013), (-.043, .013), (-.050, .006), (-.050, -.010), (-.059, -.019), (-.077, -.019), (-.085, -.027), (-.098, -.027)],
        [(-.036, .010), (-.045, .010), (-.053, .002), (-.053, -.012), (-.062, -.021), (-.083, -.021), (-.091, -.029), (-.104, -.029)],
        [(-.025, .008), (-.025, .002), (-.017, -.006), (-.013, -.006)],
        [(-.021, .008), (-.021, .001), (-.011, -.009), (-.005, -.009)],
        [(-.015, .026), (.000, .026), (.010, .016), (.035, .016), (.045, .006), (.060, .006)],
        [(-.015, .023), (.002, .023), (.012, .013), (.037, .013), (.047, .003), (.062, .003)],
        [(.044, .025), (.055, .025), (.063, .017), (.080, .017), (.088, .009), (.103, .009)],
        [(.044, .031), (.065, .031), (.075, .021), (.091, .021), (.100, .012), (.106, .012)],
        [(-.104, .070), (-.092, .070), (-.080, .082), (-.040, .082), (-.030, .092), (-.010, .092), (.000, .102)],
        [(-.104, .066), (-.090, .066), (-.078, .078), (-.042, .078), (-.032, .088), (-.012, .088), (-.002, .098), (.008, .098)],
        [(.044, -.023), (.055, -.023), (.065, -.013), (.085, -.013), (.095, -.003), (.106, -.003)],
        [(-.062, .002), (-.070, -.006), (-.082, -.006), (-.092, -.016), (-.102, -.016)],
        [(.012, -.038), (.024, -.038), (.034, -.048), (.050, -.048), (.060, -.058), (.080, -.058)],
        [(.010, -.034), (.022, -.034), (.032, -.044), (.048, -.044), (.058, -.054), (.078, -.054)],
        [(.055, .040), (.063, .040), (.071, .048), (.086, .048), (.094, .056), (.102, .056)],
    ]
    traces = [[(x, y, ztr) for x, y in path] for path in routes]
    owner(G.make_poly_curve(
        "PCB_Traces_Top", traces, 0.00019, mats["gold"], c_pcb), "PCB")

    # Black epoxy MCU + RF can + passives.
    owner(G.make_rounded_slab(
        "PCB_MCU_U1", 0.020, 0.020, 0.0024, 0.0022, (-0.025, 0.018, 0.0228),
        mats["epoxy"], c_pcb, bevel=0.00025, segments=2, n=8), "PCB")
    owner(G.make_cylinder(
        "PCB_MCU_Pin1_Mark", 0.00070, 0.00008, (-0.031, 0.024, 0.02404),
        mats["shield"], c_pcb, vertices=20, bevel=0.0), "PCB")
    owner(G.make_rounded_slab(
        "PCB_RF_Shield", 0.026, 0.016, 0.0018, 0.0024, (0.031, 0.028, 0.0225),
        mats["shield"], c_pcb, bevel=0.00040, segments=3, n=10), "PCB")
    owner(G.make_rounded_slab(
        "PCB_RF_Shield_Emboss", 0.018, 0.009, 0.00025, 0.0015,
        (0.031, 0.028, 0.023525), mats["shield"], c_pcb, bevel=0.00011,
        segments=2, n=8), "PCB")
    owner(G.make_torus(
        "PCB_Inductor_L1_Coil", 0.0046, 0.00155, (0.031, -0.027, 0.0228),
        mats["copper"], c_pcb, major_seg=48, minor_seg=12), "PCB")
    owner(G.make_cylinder(
        "PCB_Inductor_L1_Core", 0.0029, 0.0026, (0.031, -0.027, 0.0229),
        mats["ferrite"], c_pcb, vertices=32, bevel=0.00025, segments=2),
        "PCB")
    owner(G.make_rounded_slab(
        "PCB_Crystal_Y1", 0.010, 0.0048, 0.0013, 0.0017, (-0.008, -0.012, 0.0223),
        mats["crystal"], c_pcb, bevel=0.00030, segments=3, n=8), "PCB")
    owner(G.make_rounded_slab(
        "PCB_OpAmp_U2", 0.0060, 0.0045, 0.0012, 0.0006, (0.070, 0.022, 0.0222),
        mats["epoxy"], c_pcb, bevel=0.00016, segments=2, n=6), "PCB")
    owner(G.make_rounded_slab(
        "PCB_LED_Status", 0.0030, 0.0018, 0.00075, 0.00055, (0.070, 0.012, 0.02198),
        mats["lcd_emission"], c_pcb, bevel=0.00012, segments=2, n=4), "PCB")

    cap_positions = [
        ("C01", -.055, .022, "cap"), ("C02", -.050, .009, "epoxy"),
        ("C03", -.055, .006, "cap"), ("C04", -.010, .034, "cap"),
        ("C05", .006, -.014, "epoxy"), ("C06", .010, -.004, "cap"),
        ("C07", .058, -.012, "cap"), ("C08", .070, -.012, "epoxy"),
        ("C09", -.072, -.030, "cap"), ("C10", .075, .040, "cap"),
        ("C11", -.034, -.036, "epoxy"),
    ]
    for tag, x, y, mk in cap_positions:
        owner(G.make_rounded_slab(
            "PCB_Cap_" + tag, 0.0034, 0.0019, 0.00115, 0.00070, (x, y, 0.022175),
            mats[mk], c_pcb, bevel=0.00014, segments=2, n=4), "PCB")

    # ----------------------------------------------- four load cell assemblies
    gauge_centers = []
    for tag, sx, sy in (("FL", -1, -1), ("FR", 1, -1), ("RL", -1, 1), ("RR", 1, 1)):
        cx, cy = sx * 0.086, sy * 0.086
        ang = math.atan2(sy, sx)
        owner(G.make_rounded_slab(
            "LoadCell_" + tag + "_Body", 0.050, 0.014, 0.0040, 0.0068,
            (cx, cy, 0.0169), mats["alum"], c_sens, bevel=0.0013,
            segments=3, n=10, rotation=(0.0, 0.0, ang)), "SENSORS")
        for gname, ox in (("A", -0.008), ("B", 0.009)):
            gx, gy = G.rotated_xy(cx, cy, ang, ox, 0.0)
            base = f"LoadCell_{tag}_Gauge_{gname}"
            owner(G.make_rounded_slab(
                base, 0.0090, 0.0060, 0.00036, 0.0014, (gx, gy, 0.01912),
                mats["kapton"], c_sens, bevel=0.00010, segments=2, n=6,
                rotation=(0.0, 0.0, ang)), "SENSORS")
            gauge_centers.append((base, gx, gy, ang))
            for pidx, pox in enumerate((-0.0033, 0.0033), 1):
                px, py = G.rotated_xy(gx, gy, ang, pox, 0.0)
                owner(G.make_cylinder(
                    base + f"_Pad_{pidx}", 0.00055, 0.00012,
                    (px, py, 0.019365), mats["contact_gold"], c_sens,
                    vertices=16, bevel=0.0), "SENSORS")

    # ------------------------------------------------------- rubber feet + bolts
    for tag, sx, sy in (("FL", -1, -1), ("FR", 1, -1), ("RL", -1, 1), ("RR", 1, 1)):
        fx, fy = sx * 0.104, sy * 0.104
        owner(G.make_annulus(
            "Foot_Rubber_" + tag, 0.018, 0.0074, 0.0080, (fx, fy, 0.0040),
            mats["rubber"], c_feet, vertices=56, bevel=0.0012, segments=3),
            "FEET")
        owner(G.make_cylinder(
            "Fastener_Steel_" + tag, 0.0062, 0.0062, (fx, fy, 0.0032),
            mats["steel"], c_feet, vertices=36, bevel=0.00055, segments=2),
            "FASTENERS")

    # --------------------------------------------------------- parent to ROOT
    all_part_objects = [ob for names in LAYER_OBJECTS.values()
                        for ob in (bpy.data.objects[n] for n in names)]
    for ob in all_part_objects:
        ob.parent = root
    bpy.context.view_layer.update()

    # ------------------------------------------------------------ studio floor
    floor = G.new_mesh_object(
        "STUDIO_Seamless_Floor",
        [(-8, -8, -0.00005), (8, -8, -0.00005), (8, 8, -0.00005), (-8, 8, -0.00005)],
        [(0, 1, 2, 3)], c_studio, smooth=False)
    floor.data.materials.append(mats["floor"])
    floor["asset_origin"] = "procedural_original_5656_v1"
    floor["render_role"] = "seamless warm-neutral studio sweep"

    # -------------------------------------------------------------- World + look
    world = bpy.data.worlds.new("WORLD_WarmNeutralDarkStudio")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.12, 0.105, 0.09, 1.0)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.55
    scene.world = world

    # ---------------------------------------------------------------- lights
    def area(name, loc, target, power, color, size, size_y,
             diffuse_factor=1.0, specular_factor=1.0):
        data = bpy.data.lights.new(name, "AREA")
        data.shape = "RECTANGLE"
        data.size = size
        data.size_y = size_y
        data.energy = power
        data.color = color
        data.diffuse_factor = diffuse_factor
        data.specular_factor = specular_factor
        ob = bpy.data.objects.new(name, data)
        c_light.objects.link(ob)
        ob.location = loc
        G.point_light(ob, target)
        ob["asset_origin"] = "procedural_original_5656_v1"
        return ob

    area("LIGHT_Key_Warm_Softbox", (-0.42, -0.48, 0.62), (0, 0, 0.035),
         7.8, (1.0, 0.89, 0.79), 0.56, 0.42,
         diffuse_factor=1.0, specular_factor=0.14)
    area("LIGHT_Fill_Cool_Softbox", (0.50, -0.30, 0.42), (0, 0, 0.030),
         2.8, (0.78, 0.88, 1.0), 0.48, 0.52,
         diffuse_factor=1.0, specular_factor=0.08)
    area("LIGHT_Rim_Strip_Warm", (0.31, 0.42, 0.52), (0, 0, 0.030),
         6.0, (1.0, 0.94, 0.86), 0.40, 0.075,
         diffuse_factor=0.50, specular_factor=0.60)
    area("LIGHT_Back_Halo", (-0.08, 0.56, 0.33), (0, 0, 0.035),
         4.2, (1.0, 0.83, 0.70), 0.78, 0.28,
         diffuse_factor=0.85, specular_factor=0.05)
    sweep = area("LIGHT_Softbox_Glass_Sweep", (-0.25, -0.25, 0.64),
                 (0, 0, 0.035), 2.4, (1.0, 0.96, 0.90), 0.34, 0.038,
                 diffuse_factor=0.15, specular_factor=0.85)

    # ------------------------------------------------------------- final camera
    cam_data = bpy.data.cameras.new("CAM_Product_Lens58")
    cam_data.lens = 58.0
    cam_data.sensor_width = 36.0
    cam_data.sensor_fit = "HORIZONTAL"
    cam_data.clip_start = 0.02
    cam_data.clip_end = 100.0
    cam_data.dof.use_dof = False
    cam = bpy.data.objects.new("CAM_Product_OneTake", cam_data)
    c_cam.objects.link(cam)
    cam["asset_origin"] = "procedural_original_5656_v1"
    scene.camera = cam

    # ------------------------------------------------------- baked-key samples
    cam_frames = [k[0] for k in A.CAMERA_KEYS]
    cam_pos = [Vector(k[1]) for k in A.CAMERA_KEYS]
    cam_tgt = [Vector(k[2]) for k in A.CAMERA_KEYS]
    all_names = [n for names in LAYER_OBJECTS.values() for n in names]
    layer_by_obj = {n: ly for ly, names in LAYER_OBJECTS.items() for n in names}
    base_local = {n: Vector(bpy.data.objects[n].location) for n in all_names}

    for f in range(A.FRAME_START, A.FRAME_END + 1):
        scene.frame_set(f)
        rz = A.root_z(f)
        root.location = (0.0, 0.0, rz)
        root.keyframe_insert(data_path="location", frame=f, group="ROOT_HoverRelease")
        for n in all_names:
            ob = bpy.data.objects[n]
            off = A.layer_offset(f, layer_by_obj[n])
            ob.location = base_local[n] + Vector((0.0, 0.0, off))
            ob.keyframe_insert(data_path="location", frame=f, group="Layers_"+layer_by_obj[n])
        loc = A.hermite(f, cam_frames, cam_pos)
        tgt = A.hermite(f, cam_frames, cam_tgt)
        cam.location = loc
        cam.rotation_euler = (tgt - loc).to_track_quat("-Z", "Y").to_euler()
        cam.keyframe_insert(data_path="location", frame=f, group="Camera_OneTake_Arc")
        cam.keyframe_insert(data_path="rotation_euler", frame=f, group="Camera_OneTake_Arc")
        sweep.location.x = A.sweep_x(f)
        G.point_light(sweep, (0, 0, 0.035))
        sweep.keyframe_insert(data_path="location", frame=f, group="Glass_Highlight_Sweep")
        sweep.keyframe_insert(data_path="rotation_euler", frame=f, group="Glass_Highlight_Sweep")

    # LCD self-luminous animation on the shared emissive material.
    em_mat = mats["lcd_emission"]
    em_bsdf = next(n for n in em_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    em_input = em_bsdf.inputs["Emission Strength"]
    for f in range(A.FRAME_START, A.FRAME_END + 1):
        em_input.default_value = A.emission_strength(f)
        em_input.keyframe_insert(data_path="default_value", frame=f)

    # ------------------------------------------------------ render defaults
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    scene.cycles.samples = 96
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.025
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.max_bounces = 12
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 6
    scene.cycles.transmission_bounces = 12
    scene.cycles.transparent_max_bounces = 12
    scene.cycles.volume_bounces = 2
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.cycles.sample_clamp_indirect = 8.0
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.render.pixel_aspect_x = 1.0
    scene.render.pixel_aspect_y = 1.0
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "16"
    scene.render.image_settings.compression = 15
    scene.render.filepath = "//../04_render/shot_01/5656_"
    scene.view_settings.view_transform = "AgX"
    for look in ("AgX - Medium High Contrast", "Medium High Contrast", "AgX - Medium High Contrast"):
        try:
            scene.view_settings.look = look
            break
        except Exception:
            continue
    scene.view_settings.exposure = -0.65
    scene.view_settings.gamma = 1.0
    scene["film_title"] = "5656 — 68.4 KG / scale exploded study"
    scene["author_origin"] = "Original procedural scene made for order 5656 (bid 73357)"
    scene["frame_rate_note"] = "24 fps, frames 1-288 inclusive, 12.000 s"
    scene["simulation_note"] = "Final delivery includes baked rigid-body pass on four load-cell assemblies; see manifest."
    scene["generator_pipeline"] = "build_scale_scene.py -> finalize_sim_and_publish.py"

    scene.frame_set(1)
    bpy.context.view_layer.update()

    # --------------------------------------------------------- build report
    depsgraph = bpy.context.evaluated_depsgraph_get()
    mesh_objs, curve_objs, light_objs, other_objs = [], [], [], []
    tri_total = 0
    poly_eval_total = 0
    for ob in bpy.data.objects:
        if ob.type == "MESH":
            mesh_objs.append(ob)
            ev = ob.evaluated_get(depsgraph)
            ev.data.calc_loop_triangles()
            tri_total += len(ev.data.loop_triangles)
            poly_eval_total += len(ev.data.polygons)
        elif ob.type == "CURVE":
            curve_objs.append(ob)
        elif ob.type == "LIGHT":
            light_objs.append(ob)
        else:
            other_objs.append(ob)

    report = {
        "asset": "5656 original procedural scale exploded film, generator v1",
        "order_id": 5656, "bid_id": 73357,
        "blender_version": bpy.app.version_string,
        "blender_build_commit": bpy.app.build_commit_timestamp,
        "file_scene": scene.name,
        "prebake_blend": str(BUILD_BLEND),
        "frame_start": scene.frame_start, "frame_end": scene.frame_end,
        "fps": scene.render.fps, "duration_s": (scene.frame_end - scene.frame_start + 1) / scene.render.fps,
        "resolution": [scene.render.resolution_x, scene.render.resolution_y],
        "lens_mm": cam_data.lens,
        "camera_count_renderable": sum(1 for o in bpy.data.objects if o.type == "CAMERA"),
        "units": "METRIC, scale_length=1.0; geometry authored in metres",
        "mesh_object_count": len(mesh_objs),
        "curve_object_count": len(curve_objs),
        "light_count": len(light_objs),
        "empty_and_camera_count": len(other_objs),
        "evaluated_mesh_polygons_before_sim": poly_eval_total,
        "evaluated_mesh_triangles_before_sim": tri_total,
        "material_keys": add_solid_materials_to_report(mats),
        "procedural_material_nodes": len(bpy.data.materials),
        "texture_image_datablocks": len(bpy.data.images),
        "external_libraries": len(bpy.data.libraries),
        "layers": {k: sorted(v) for k, v in LAYER_OBJECTS.items()},
        "layer_offsets_m": A.LAYER_OFFSETS,
        "layer_windows_frames": A.LAYER_WINDOWS,
        "root_hover_m": A.ROOT_HOVER, "root_release_m": A.ROOT_RELEASE,
        "emission_keys": [list(x) for x in A.EMISSION_KEYS],
        "camera_keys": [[k[0], list(k[1]), list(k[2])] for k in A.CAMERA_KEYS],
        "sweep_x_keys": [list(x) for x in A.SWEEP_KEYS],
        "pending_stages": ["rigid body bake / verified cache", "final publication of .blend"],
    }
    BUILD_BLEND.parent.mkdir(parents=True, exist_ok=True)
    BUILD_REPORT.parent.mkdir(parents=True, exist_ok=True)
    BUILD_REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(BUILD_BLEND), check_existing=False)
    print("BUILD_OK", str(BUILD_BLEND), "objects", len(mesh_objs), "curves",
          len(curve_objs), "polys_eval", poly_eval_total, "tris", tri_total)


if __name__ == "__main__":
    build()
