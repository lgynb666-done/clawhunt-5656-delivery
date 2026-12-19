"""Read-only BOM/inventory export from the delivered blend (no file mutations)."""
import bpy
import json
from pathlib import Path
from mathutils import Vector

scene = bpy.context.scene
scene.frame_set(1)
bpy.context.view_layer.update()

objects = []
for ob in sorted(scene.objects, key=lambda o: o.name):
    row = {
        "name": ob.name, "type": ob.type,
        "parent": ob.parent.name if ob.parent else "",
        "collections": sorted(c.name for c in ob.users_collection),
        "hide_render": bool(ob.hide_render),
        "materials": [slot.material.name if slot.material else "" for slot in ob.material_slots] if ob.type in {"MESH", "CURVE"} else [],
    }
    if ob.type in {"MESH", "CURVE"}:
        # World-space evaluated bounds at frame 1, before any explosion.
        eo = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
        corners = [eo.matrix_world @ Vector(c) for c in eo.bound_box]
        mn = [min(p[i] for p in corners) for i in range(3)]
        mx = [max(p[i] for p in corners) for i in range(3)]
        row["bounds_min_m"] = [round(v, 6) for v in mn]
        row["bounds_max_m"] = [round(v, 6) for v in mx]
        row["size_m"] = [round(mx[i] - mn[i], 6) for i in range(3)]
        row["polygons"] = len(ob.data.polygons) if ob.type == "MESH" else None
    if ob.type == "CAMERA":
        row.update({"lens_mm": ob.data.lens, "camera_type": ob.data.type,
                    "clip_start_m": ob.data.clip_start, "clip_end_m": ob.data.clip_end,
                    "dof_enabled": bool(ob.data.dof.use_dof), "dof_focus_object": ob.data.dof.focus_object.name if ob.data.dof.focus_object else ""})
    if ob.type == "LIGHT":
        row.update({"light_type": ob.data.type, "energy_w": ob.data.energy, "color": list(ob.data.color)})
    objects.append(row)

materials = []
for mat in sorted(bpy.data.materials, key=lambda m: m.name):
    nodes = list(mat.node_tree.nodes) if mat.node_tree else []
    materials.append({"name": mat.name, "users": mat.users, "use_nodes": bool(mat.use_nodes),
                      "node_count": len(nodes),
                      "node_types": sorted(sorted(set(n.bl_idname for n in nodes))),
                      "principled_count": sum(1 for n in nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"),
                      "tex_image_count": sum(1 for n in nodes if n.bl_idname == "ShaderNodeTexImage")})

collections = []
for c in sorted(bpy.data.collections, key=lambda x: x.name):
    collections.append({"name": c.name, "objects": len(c.objects), "children": sorted(ch.name for ch in c.children)})

lineage = set()
for ob in scene.objects:
    cur = ob.parent
    while cur is not None:
        if cur.name == "ROOT_Product_ExplodedRig":
            lineage.add(ob.name)
            break
        cur = cur.parent

out = {
    "scene": scene.name, "objects_total": len(objects),
    "collections": collections,
    "object_type_counts": {t: sum(1 for o in objects if o["type"] == t) for t in sorted(set(o["type"] for o in objects))},
    "product_lineage_objects": len(lineage), "product_lineage_names": sorted(lineage),
    "materials": materials, "material_count": len(materials),
    "images": [im.name for im in bpy.data.images], "libraries": [l.filepath for l in bpy.data.libraries],
    "objects": objects,
}
print("INVENTORY_JSON_BEGIN")
print(json.dumps(out, ensure_ascii=False))
print("INVENTORY_JSON_END")
