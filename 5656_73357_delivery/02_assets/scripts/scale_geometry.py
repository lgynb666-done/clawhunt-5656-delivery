"""Procedural geometry helpers for the original 5656 body-scale film.

No external meshes, textures, fonts, or add-ons are used. Everything is
generated from Blender's Python API. Sizes are in metres, Z is up.
"""
import math
import bpy
import bmesh
from mathutils import Vector, Matrix


def _link(obj, collection):
    if collection is not None:
        collection.objects.link(obj)
    return obj


def rounded_rect_points(w, d, r, n=12, cx=0.0, cy=0.0):
    """CCW rounded-rectangle boundary, 4*(n+1) unique points."""
    if r <= 0 or r > min(w, d) / 2 + 1e-9:
        raise ValueError(f"bad radius {r} for {w} x {d}")
    a, b = w / 2 - r, d / 2 - r
    corners = [((a, -b), -90.0), ((a, b), 0.0), ((-a, b), 90.0), ((-a, -b), 180.0)]
    out = []
    for (ox, oy), start in corners:
        for i in range(n + 1):
            ang = math.radians(start + 90.0 * i / n)
            out.append((cx + ox + r * math.cos(ang),
                        cy + oy + r * math.sin(ang)))
    return out


def new_mesh_object(name, verts, faces, collection=None, smooth=True):
    me = bpy.data.meshes.new(name + "_mesh")
    me.from_pydata(verts, [], faces)
    me.update()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.update()
    if smooth:
        for poly in me.polygons:
            poly.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    _link(ob, collection)
    return ob


def add_bevel(ob, width=0.0008, segments=3, angle=30.0, weighted=True):
    if width <= 0:
        return
    b = ob.modifiers.new("Bevel_Editable", "BEVEL")
    b.width = width
    b.segments = segments
    b.limit_method = "ANGLE"
    b.angle_limit = math.radians(angle)
    b.use_clamp_overlap = True
    b.harden_normals = True
    try:
        b.miter_outer = "MITER_ARC"
    except Exception:
        pass
    if weighted:
        w = ob.modifiers.new("WeightedNormals_Editable", "WEIGHTED_NORMAL")
        w.keep_sharp = True
        w.weight = 50
        try:
            w.mode = "FACE_AREA"
        except Exception:
            pass


def make_rounded_slab(name, w, d, h, r, loc, mat, collection=None,
                      bevel=0.0006, segments=3, n=12, rotation=(0, 0, 0),
                      weighted=True, angle=30.0):
    pts = rounded_rect_points(w, d, r, n=n)
    m = len(pts)
    z0, z1 = -h / 2, h / 2
    verts = [(x, y, z0) for x, y in pts] + [(x, y, z1) for x, y in pts]
    faces = [tuple(reversed(range(m))), tuple(range(m, 2 * m))]
    for i in range(m):
        j = (i + 1) % m
        faces.append((i, j, m + j, m + i))
    ob = new_mesh_object(name, verts, faces, collection)
    ob.location = loc
    ob.rotation_euler = rotation
    if mat is not None:
        ob.data.materials.append(mat)
    ob["asset_origin"] = "procedural_original_5656_v1"
    add_bevel(ob, width=bevel, segments=segments, angle=angle, weighted=weighted)
    return ob


def make_cup_tray(name, outer_w, outer_d, outer_r, inner_w, inner_d, inner_r,
                  z_bottom, z_floor, z_top, mat, collection=None, n=14,
                  bevel=0.0018, segments=3):
    """Closed manifold shallow tray: outer walls, thick floor, open cavity."""
    op = rounded_rect_points(outer_w, outer_d, outer_r, n=n)
    ip = rounded_rect_points(inner_w, inner_d, inner_r, n=n)
    m = len(op)
    verts = (
        [(x, y, z_bottom) for x, y in op] +   # 0 outer bottom
        [(x, y, z_top) for x, y in op] +      # m outer top
        [(x, y, z_top) for x, y in ip] +      # 2m inner top
        [(x, y, z_floor) for x, y in ip]      # 3m inner floor
    )
    faces = []
    faces.append(tuple(reversed(range(0, m))))
    faces.append(tuple(range(3 * m, 4 * m)))  # cavity floor (normal +Z)
    for i in range(m):
        j = (i + 1) % m
        faces.append((i, j, m + j, m + i))                         # outer wall
        faces.append((m + i, m + j, 2 * m + j, 2 * m + i))         # rim top
        faces.append((3 * m + i, 3 * m + j, 2 * m + j, 2 * m + i)) # inner wall
    ob = new_mesh_object(name, verts, faces, collection)
    ob.data.materials.append(mat)
    ob["asset_origin"] = "procedural_original_5656_v1"
    add_bevel(ob, width=bevel, segments=segments, angle=28.0, weighted=True)
    return ob


def make_ring_band(name, outer_w, outer_d, outer_r, inner_w, inner_d, inner_r,
                   z0, z1, mat, collection=None, n=18, bevel=0.00035,
                   segments=2):
    op = rounded_rect_points(outer_w, outer_d, outer_r, n=n)
    ip = rounded_rect_points(inner_w, inner_d, inner_r, n=n)
    m = len(op)
    verts = (
        [(x, y, z0) for x, y in op] +
        [(x, y, z1) for x, y in op] +
        [(x, y, z1) for x, y in ip] +
        [(x, y, z0) for x, y in ip]
    )
    faces = []
    for i in range(m):
        j = (i + 1) % m
        faces.append((i, j, m + j, m + i))                         # outer wall
        faces.append((m + i, m + j, 2 * m + j, 2 * m + i))         # top
        faces.append((2 * m + i, 2 * m + j, 3 * m + j, 3 * m + i)) # inner wall
        faces.append((3 * m + i, 3 * m + j, j, i))                 # bottom
    ob = new_mesh_object(name, verts, faces, collection)
    ob.data.materials.append(mat)
    ob["asset_origin"] = "procedural_original_5656_v1"
    add_bevel(ob, width=bevel, segments=segments, angle=30.0, weighted=True)
    return ob


def make_cylinder(name, radius, depth, loc, mat, collection=None,
                  rotation=(0, 0, 0), vertices=48, bevel=0.0002, segments=2,
                  radius2=None):
    me = bpy.data.meshes.new(name + "_mesh")
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=vertices,
        radius1=radius, radius2=(radius if radius2 is None else radius2),
        depth=depth)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    _link(ob, collection)
    ob.location = loc
    ob.rotation_euler = rotation
    ob.data.materials.append(mat)
    ob["asset_origin"] = "procedural_original_5656_v1"
    add_bevel(ob, width=bevel, segments=segments, angle=30.0, weighted=True)
    return ob


def make_annulus(name, outer_r, inner_r, height, loc, mat, collection=None,
                 vertices=64, bevel=0.0010, segments=3):
    verts = []
    for z in (-height / 2, height / 2):
        for r in (outer_r, inner_r):
            for k in range(vertices):
                a = 2 * math.pi * k / vertices
                verts.append((r * math.cos(a), r * math.sin(a), z))
    ob_idx, ot_idx, it_idx, ib_idx = 0, vertices, 2 * vertices, 3 * vertices
    faces = []
    for k in range(vertices):
        j = (k + 1) % vertices
        faces.append((ob_idx + k, ob_idx + j, ot_idx + j, ot_idx + k))  # outer
        faces.append((ot_idx + k, ot_idx + j, it_idx + j, it_idx + k))  # top
        faces.append((it_idx + k, it_idx + j, ib_idx + j, ib_idx + k))  # inner
        faces.append((ib_idx + k, ib_idx + j, ob_idx + j, ob_idx + k))  # bottom
    ob = new_mesh_object(name, verts, faces, collection)
    ob.location = loc
    ob.data.materials.append(mat)
    ob["asset_origin"] = "procedural_original_5656_v1"
    add_bevel(ob, width=bevel, segments=segments, angle=30.0, weighted=True)
    return ob


def make_torus(name, major_r, minor_r, loc, mat, collection=None,
               major_seg=56, minor_seg=14, rotation=(0, 0, 0)):
    verts, faces = [], []
    for i in range(major_seg):
        a = 2 * math.pi * i / major_seg
        for j in range(minor_seg):
            b = 2 * math.pi * j / minor_seg
            rr = major_r + minor_r * math.cos(b)
            verts.append((rr * math.cos(a), rr * math.sin(a),
                          minor_r * math.sin(b)))
    for i in range(major_seg):
        ni = (i + 1) % major_seg
        for j in range(minor_seg):
            nj = (j + 1) % minor_seg
            faces.append((i * minor_seg + j, ni * minor_seg + j,
                          ni * minor_seg + nj, i * minor_seg + nj))
    ob = new_mesh_object(name, verts, faces, collection)
    ob.location = loc
    ob.rotation_euler = rotation
    ob.data.materials.append(mat)
    ob["asset_origin"] = "procedural_original_5656_v1"
    return ob


def boxes_mesh(name, boxes, mat, collection=None, origin=(0, 0, 0)):
    """Build a single mesh from axis-aligned boxes.
    boxes: list of (xmin,xmax,ymin,ymax,zmin,zmax), global metres.
    """
    ox, oy, oz = origin
    verts, faces = [], []
    for (x0, x1, y0, y1, z0, z1) in boxes:
        b = len(verts)
        verts.extend([
            (x0 - ox, y0 - oy, z0 - oz), (x1 - ox, y0 - oy, z0 - oz),
            (x1 - ox, y1 - oy, z0 - oz), (x0 - ox, y1 - oy, z0 - oz),
            (x0 - ox, y0 - oy, z1 - oz), (x1 - ox, y0 - oy, z1 - oz),
            (x1 - ox, y1 - oy, z1 - oz), (x0 - ox, y1 - oy, z1 - oz)])
        faces.extend([tuple(b + k for k in f) for f in (
            (0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
            (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))])
    ob = new_mesh_object(name, verts, faces, collection, smooth=False)
    ob.location = origin
    ob.data.materials.append(mat)
    ob["asset_origin"] = "procedural_original_5656_v1"
    return ob


def rotated_xy(cx, cy, angle, ox, oy):
    c, s = math.cos(angle), math.sin(angle)
    return (cx + ox * c - oy * s, cy + ox * s + oy * c)


def make_poly_curve(name, polylines, bevel_depth, mat, collection=None):
    cu = bpy.data.curves.new(name + "_curve", "CURVE")
    cu.dimensions = "3D"
    cu.resolution_u = 1
    cu.bevel_depth = bevel_depth
    cu.bevel_resolution = 1
    cu.resolution_u = 1
    cu.use_fill_caps = True
    for pts in polylines:
        sp = cu.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        for p, co in zip(sp.points, pts):
            p.co = (co[0], co[1], co[2], 1.0)
    ob = bpy.data.objects.new(name, cu)
    _link(ob, collection)
    ob.data.materials.append(mat)
    ob["asset_origin"] = "procedural_original_5656_v1"
    return ob


def point_light(ob, target):
    direction = Vector(target) - ob.location
    ob.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
