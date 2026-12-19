"""Original procedural PBR node materials for the 5656 body-scale film.

No image textures, HDRIs, fonts or third-party assets are referenced. All
surface variation is procedural in Blender 5.3.
"""
import bpy


def _principled(mat):
    mat.use_nodes = True
    nt = mat.node_tree
    for n in nt.nodes:
        if n.type == "BSDF_PRINCIPLED":
            return nt, n
    n = nt.nodes.new("ShaderNodeBsdfPrincipled")
    out = next((x for x in nt.nodes if x.type == "OUTPUT_MATERIAL"), None)
    if out is None:
        out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(n.outputs["BSDF"], out.inputs["Surface"])
    return nt, n


def _set(bsdf, **kwargs):
    names = {
        "base_color": "Base Color", "metallic": "Metallic",
        "roughness": "Roughness", "ior": "IOR", "alpha": "Alpha",
        "transmission": "Transmission Weight",
        "coat_weight": "Coat Weight", "coat_roughness": "Coat Roughness",
        "anisotropic": "Anisotropic IOR Level",
        "specular": "Specular IOR Level",
        "emission_color": "Emission Color",
        "emission_strength": "Emission Strength",
    }
    for key, val in kwargs.items():
        name = names[key]
        if name not in bsdf.inputs and key == "anisotropic":
            name = "Anisotropic"
        if name in bsdf.inputs:
            try:
                bsdf.inputs[name].default_value = val
            except Exception as exc:
                print("MAT_INPUT_WARN", name, exc)


def _new(name, **kwargs):
    mat = bpy.data.materials.new(name)
    nt, bsdf = _principled(mat)
    _set(bsdf, **kwargs)
    mat["asset_origin"] = "procedural_original_5656_v1"
    return mat, nt, bsdf


def _texture_coords(nt, scale=(1, 1, 1), loc=(0, 0, 0)):
    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = loc
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.location = (loc[0] + 180, loc[1])
    mp.inputs["Scale"].default_value = scale
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    return tc, mp


def _micro_bump(nt, bsdf, scale, strength, distance, detail=2.0, rough=0.6,
                stretch=(1, 1, 1), loc=(-620, -160)):
    tc, mp = _texture_coords(nt, stretch, loc)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (loc[0] + 360, loc[1])
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = detail
    noise.inputs["Roughness"].default_value = rough
    nt.links.new(mp.outputs["Vector"], noise.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (loc[0] + 560, loc[1] - 20)
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = distance
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return noise, bump


def _roughness_variation(nt, bsdf, noise, lo, hi, loc=(-120, 140)):
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.location = loc
    mr.inputs["From Min"].default_value = 0.25
    mr.inputs["From Max"].default_value = 0.75
    mr.inputs["To Min"].default_value = lo
    mr.inputs["To Max"].default_value = hi
    nt.links.new(noise.outputs["Fac"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], bsdf.inputs["Roughness"])
    return mr


def make_materials():
    mats = {}

    # ---- Tempered top glass: transmissive PBR + weak green edge absorption.
    mat, nt, bsdf = _new(
        "M_GLASS_TEMP", base_color=(0.92, 0.975, 0.955, 1.0),
        metallic=0.0, roughness=0.030, ior=1.45, transmission=1.0,
        coat_weight=0.0, coat_roughness=0.05, specular=0.18)
    volume = nt.nodes.new("ShaderNodeVolumeAbsorption")
    volume.location = (30, -250)
    volume.inputs["Color"].default_value = (0.63, 0.92, 0.84, 1.0)
    volume.inputs["Density"].default_value = 1.2
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    nt.links.new(volume.outputs["Volume"], out.inputs["Volume"])
    mats["glass"] = mat

    # ---- Brushed / satin champagne stainless electrode pads.
    mat, nt, bsdf = _new(
        "M_ELECTRODE_BRUSHED", base_color=(0.58, 0.47, 0.34, 1.0),
        metallic=1.0, roughness=0.32, anisotropic=0.56, specular=0.46)
    noise, _ = _micro_bump(nt, bsdf, scale=3.2, strength=0.11,
                           distance=0.00015, detail=2.5, rough=0.62,
                           stretch=(1.0, 260.0, 12.0))
    _roughness_variation(nt, bsdf, noise, 0.17, 0.30)
    mats["electrode"] = mat

    # ---- Satin warm-pearl ABS housing with very fine tool grain.
    mat, nt, bsdf = _new(
        "M_ABS_WARM_PEARL", base_color=(0.56, 0.50, 0.42, 1.0),
        metallic=0.0, roughness=0.43, specular=0.42, coat_weight=0.10,
        coat_roughness=0.24)
    noise, _ = _micro_bump(nt, bsdf, scale=780.0, strength=0.10,
                           distance=0.00010, detail=2.0, rough=0.55)
    _roughness_variation(nt, bsdf, noise, 0.385, 0.47)
    mats["abs"] = mat

    # ---- Rubber.
    mat, nt, bsdf = _new(
        "M_RUBBER_FEET", base_color=(0.026, 0.025, 0.024, 1.0),
        metallic=0.0, roughness=0.73, specular=0.30)
    _micro_bump(nt, bsdf, scale=210.0, strength=0.16, distance=0.00018)
    mats["rubber"] = mat
    mat, nt, bsdf = _new(
        "M_GASKET_RUBBER", base_color=(0.018, 0.018, 0.017, 1.0),
        metallic=0.0, roughness=0.60, specular=0.32)
    mats["gasket"] = mat

    # ---- LCD surface and emissive graphics.
    mat, nt, bsdf = _new(
        "M_LCD_GLASS", base_color=(0.006, 0.018, 0.015, 1.0),
        metallic=0.0, roughness=0.105, specular=0.55, coat_weight=0.46,
        coat_roughness=0.06, emission_color=(0.015, 0.105, 0.078, 1.0),
        emission_strength=0.10)
    mats["lcd_glass"] = mat
    mat, nt, bsdf = _new(
        "M_LCD_EMISSION", base_color=(0.008, 0.025, 0.018, 1.0),
        metallic=0.0, roughness=0.20, emission_color=(0.30, 1.0, 0.72, 1.0),
        emission_strength=4.8)
    mats["lcd_emission"] = mat
    mat, nt, bsdf = _new(
        "M_MODULE_GRAPHITE", base_color=(0.042, 0.041, 0.038, 1.0),
        metallic=0.55, roughness=0.31, specular=0.45, anisotropic=0.25)
    mats["graphite"] = mat
    mat, nt, bsdf = _new(
        "M_BUTTON_CHAMPAGNE", base_color=(0.55, 0.44, 0.31, 1.0),
        metallic=1.0, roughness=0.24, anisotropic=0.35, coat_weight=0.12,
        coat_roughness=0.08)
    mats["button"] = mat

    # ---- PCB.
    mat, nt, bsdf = _new(
        "M_PCB_EMERALD_MASK", base_color=(0.010, 0.085, 0.058, 1.0),
        metallic=0.0, roughness=0.35, coat_weight=0.16, coat_roughness=0.26,
        specular=0.30)
    mats["pcb"] = mat
    mat, nt, bsdf = _new(
        "M_PCB_ENIG_GOLD", base_color=(0.82, 0.52, 0.18, 1.0),
        metallic=0.95, roughness=0.235)
    mats["gold"] = mat
    mat, nt, bsdf = _new(
        "M_EPOXY_BLACK", base_color=(0.012, 0.012, 0.013, 1.0),
        metallic=0.0, roughness=0.36, specular=0.42)
    mats["epoxy"] = mat
    mat, nt, bsdf = _new(
        "M_SHIELD_NICKEL", base_color=(0.60, 0.61, 0.61, 1.0),
        metallic=0.96, roughness=0.31)
    _micro_bump(nt, bsdf, scale=480.0, strength=0.08, distance=0.00008)
    mats["shield"] = mat
    mat, nt, bsdf = _new(
        "M_ALUM_SENSOR", base_color=(0.67, 0.69, 0.70, 1.0),
        metallic=1.0, roughness=0.29, anisotropic=0.42)
    noise, _ = _micro_bump(nt, bsdf, scale=4.0, strength=0.085,
                           distance=0.000095, detail=2.2,
                           stretch=(1.0, 160.0, 8.0))
    _roughness_variation(nt, bsdf, noise, 0.24, 0.34)
    mats["alum"] = mat
    mat, nt, bsdf = _new(
        "M_KAPTON_GAUGE", base_color=(0.50, 0.235, 0.045, 1.0),
        metallic=0.20, roughness=0.29, coat_weight=0.30,
        coat_roughness=0.12, specular=0.48)
    mats["kapton"] = mat
    mat, nt, bsdf = _new(
        "M_GOLD_CONTACT", base_color=(0.86, 0.66, 0.30, 1.0),
        metallic=1.0, roughness=0.20)
    mats["contact_gold"] = mat
    mat, nt, bsdf = _new(
        "M_COPPER_COIL", base_color=(0.77, 0.295, 0.10, 1.0),
        metallic=1.0, roughness=0.255)
    mats["copper"] = mat
    mat, nt, bsdf = _new(
        "M_FERRITE_CORE", base_color=(0.024, 0.027, 0.033, 1.0),
        metallic=0.0, roughness=0.45, specular=0.38)
    mats["ferrite"] = mat
    mat, nt, bsdf = _new(
        "M_CERAMIC_CAP", base_color=(0.47, 0.29, 0.145, 1.0),
        metallic=0.0, roughness=0.33, specular=0.42)
    mats["cap"] = mat
    mat, nt, bsdf = _new(
        "M_CRYSTAL_CAN", base_color=(0.72, 0.73, 0.75, 1.0),
        metallic=0.92, roughness=0.20)
    mats["crystal"] = mat
    mat, nt, bsdf = _new(
        "M_BRASS_STANDOFF", base_color=(0.57, 0.41, 0.18, 1.0),
        metallic=1.0, roughness=0.27)
    mats["brass"] = mat
    mat, nt, bsdf = _new(
        "M_STEEL_FASTENER", base_color=(0.54, 0.55, 0.57, 1.0),
        metallic=1.0, roughness=0.24)
    mats["steel"] = mat

    # ---- Seamless warm-grey studio floor: procedural radial falloff.
    mat, nt, bsdf = _new(
        "M_STUDIO_FLOOR", base_color=(0.35, 0.32, 0.285, 1.0),
        metallic=0.0, roughness=0.62, specular=0.30)
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    geo.location = (-700, 130)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-500, 130)
    nt.links.new(geo.outputs["Position"], sep.inputs["Vector"])
    comb = nt.nodes.new("ShaderNodeCombineXYZ")
    comb.location = (-310, 80)
    nt.links.new(sep.outputs["X"], comb.inputs["X"])
    nt.links.new(sep.outputs["Y"], comb.inputs["Y"])
    length = nt.nodes.new("ShaderNodeVectorMath")
    length.operation = "LENGTH"
    length.location = (-130, 80)
    nt.links.new(comb.outputs["Vector"], length.inputs[0])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (60, 100)
    ramp.color_ramp.elements[0].position = 0.12
    ramp.color_ramp.elements[0].color = (0.46, 0.415, 0.37, 1.0)
    ramp.color_ramp.elements[1].position = 0.90
    ramp.color_ramp.elements[1].color = (0.255, 0.232, 0.208, 1.0)
    mid = ramp.color_ramp.elements.new(0.45)
    mid.color = (0.36, 0.328, 0.292, 1.0)
    mapr = nt.nodes.new("ShaderNodeMapRange")
    mapr.location = (-100, -110)
    mapr.inputs["From Min"].default_value = 0.15
    mapr.inputs["From Max"].default_value = 2.2
    mapr.inputs["To Min"].default_value = 0.0
    mapr.inputs["To Max"].default_value = 1.0
    nt.links.new(length.outputs["Value"], mapr.inputs["Value"])
    nt.links.new(mapr.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    mats["floor"] = mat
    return mats
