"""Project the evaluated product bounds through the saved camera.

Read-only QA for original 5656 scene. Run:
blender --background 03_cache/5656_final.blend --python check_framing.py
Prints normalized bottom-left bounds for every frame. Values outside [0,1]
mean that some product geometry extends beyond the rendered frame.
"""
import bpy
import json
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

scene = bpy.context.scene
cam = scene.camera
product = []
for ob in scene.objects:
    if ob.type not in {"MESH", "CURVE"} or ob.name == "STUDIO_Seamless_Floor":
        continue
    cur = ob
    owned = False
    while cur is not None:
        if cur.name == "ROOT_Product_ExplodedRig":
            owned = True
            break
        cur = cur.parent
    if owned:
        product.append(ob)

rows = []
bad = []
for f in range(scene.frame_start, scene.frame_end + 1):
    scene.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    xs, ys = [], []
    for ob in product:
        ev = ob.evaluated_get(dg)
        mesh = ev.to_mesh()
        try:
            mw = ev.matrix_world
            for vert in mesh.vertices:
                p = world_to_camera_view(scene, cam, mw @ vert.co)
                xs.append(p.x)
                ys.append(p.y)
        finally:
            ev.to_mesh_clear()
    row = {"frame": f, "xmin": round(min(xs), 5), "xmax": round(max(xs), 5),
           "ymin": round(min(ys), 5), "ymax": round(max(ys), 5)}
    rows.append(row)
    if row["xmin"] < 0.015 or row["xmax"] > 0.985 or row["ymin"] < 0.025 or row["ymax"] > 0.975:
        bad.append(row)
print("FRAMING_SUMMARY", json.dumps({"frames": len(rows), "margin_flags": bad}, ensure_ascii=False))
for target in (1, 49, 60, 70, 78, 86, 100, 115, 125, 135, 145, 217, 238, 250, 254, 258, 263, 270, 276, 278, 288):
    print("FRAME_BOUNDS", json.dumps(rows[target - 1], ensure_ascii=False))
