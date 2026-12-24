"""WorldMesh <-> bpy Mesh, through numpy and foreach_get/set.

Layout of a converted mesh:
  positions          RW coordinates swizzled to Z-up (exact, see corners.py);
                     the import scale lives on the object, not in the mesh
  'prelit'           BYTE_COLOR point attribute (bytes kept exactly via color_srgb)
  'UVMap'            UV map, V flipped to Blender's convention
  'rw_uv_u/v'        FLOAT corner attributes: the RW UVs as read (helper that
                     keeps untouched UVs bit-exact)
  'rw_weight_<i>'    FLOAT point attribute per TFB weight set (NaN = not in set)
  'rw_sector_flags'  INT face attribute: extra 0x800000FE sector flag bits
  material_index     slot; slot -> RW material (render) or surface id (Col)
"""

import json

import bpy
import numpy as np

from madformats.worldbuild.corners import (
    flip_v,
    mesh_from_corners,
    restore_uvs,
    rw_to_zup,
    zup_to_rw,
)
from madformats.worldbuild.model import WorldMesh

PRELIT = "prelit"
# two FLOAT corner attributes: a FLOAT2 corner attribute would show up as a UV map
RAW_U, RAW_V = "rw_uv_u", "rw_uv_v"
UVMAP = "UVMap"
SECTOR_FLAGS = "rw_sector_flags"
WEIGHT_PREFIX = "rw_weight_"


def _split_degenerate(positions, tris, extra_point_arrays):
    """Blender faces need 3 distinct vertices; give a repeated vertex of a
    degenerate triangle its own copy (export merges it back: same bits)."""
    tris = tris.copy()
    bad = np.nonzero(
        (tris[:, 0] == tris[:, 1]) | (tris[:, 1] == tris[:, 2]) | (tris[:, 0] == tris[:, 2])
    )[0]
    if bad.size == 0:
        return positions, tris, extra_point_arrays, np.zeros(0, np.int64)
    src = []
    n = positions.shape[0]
    for t in bad:
        a, b, c = tris[t]
        if a == b:
            tris[t, 1] = n + len(src)
            src.append(b)
        if c in (a, b):
            tris[t, 2] = n + len(src)
            src.append(c)
    src = np.asarray(src, np.int64)
    positions = np.concatenate([positions, positions[src]])
    extra = {k: (np.concatenate([v, v[src]]) if v is not None else None) for k, v in extra_point_arrays.items()}
    return positions, tris, extra, src


def mesh_from_world(name: str, wm: WorldMesh, tri_slot: np.ndarray, weight_keys: list):
    """Create a bpy Mesh. tri_slot: material slot index per triangle."""
    point_extra = {"colors": wm.colors, "uvs": wm.uvs}
    for i, key in enumerate(weight_keys):
        point_extra[f"w{i}"] = wm.weights.get(key)
    positions, tris, extra, _ = _split_degenerate(
        rw_to_zup(wm.positions), wm.tris, point_extra
    )
    n, m = positions.shape[0], tris.shape[0]

    me = bpy.data.meshes.new(name)
    me.vertices.add(n)
    me.vertices.foreach_set("co", positions.astype(np.float32).ravel())
    me.loops.add(3 * m)
    me.loops.foreach_set("vertex_index", tris.astype(np.int32).ravel())
    me.polygons.add(m)
    me.polygons.foreach_set("loop_start", np.arange(0, 3 * m, 3, dtype=np.int32))
    me.polygons.foreach_set("material_index", np.asarray(tri_slot, np.int32))
    me.update(calc_edges=True)
    # flat-ish shading is the honest preview of a prelit world
    if hasattr(me.polygons, "foreach_set"):
        me.polygons.foreach_set("use_smooth", np.zeros(m, dtype=bool))

    if extra["colors"] is not None:
        attr = me.color_attributes.new(PRELIT, "BYTE_COLOR", "POINT")
        attr.data.foreach_set(
            "color_srgb", (extra["colors"].astype(np.float32) / 255.0).ravel()
        )
        me.color_attributes.active_color = attr
        try:
            me.color_attributes.render_color_index = me.color_attributes.active_color_index
        except AttributeError:
            pass

    if extra["uvs"] is not None:
        raw = extra["uvs"][tris.reshape(-1)]
        layer = me.uv_layers.new(name=UVMAP)
        layer.data.foreach_set("uv", flip_v(raw).ravel())
        for attr_name, col in ((RAW_U, 0), (RAW_V, 1)):
            a = me.attributes.new(attr_name, "FLOAT", "CORNER")
            a.data.foreach_set("value", np.ascontiguousarray(raw[:, col], np.float32))

    for i, key in enumerate(weight_keys):
        w = extra.get(f"w{i}")
        if w is None:
            continue
        a = me.attributes.new(f"{WEIGHT_PREFIX}{i}", "FLOAT", "POINT")
        a.data.foreach_set("value", w.astype(np.float32))

    if wm.tri_sector_flags is not None and wm.tri_sector_flags.any():
        a = me.attributes.new(SECTOR_FLAGS, "INT", "FACE")
        a.data.foreach_set("value", wm.tri_sector_flags.astype(np.int32))

    return me


def _attr_values(me, name, comp, dtype, prop):
    a = me.attributes.get(name)
    if a is None:
        return None, None
    n = len(a.data)
    out = np.empty(n * comp, dtype=dtype)
    a.data.foreach_get(prop, out)
    return (out.reshape(n, comp) if comp > 1 else out), a.domain


def world_mesh_from_bpy(
    me,
    slot_values: np.ndarray,
    weight_keys: list,
    *,
    want_colors: bool,
    want_uvs: bool,
    transform=None,
) -> WorldMesh:
    """Read a bpy Mesh (already evaluated if wanted) into a WorldMesh.

    slot_values: per material slot, the RW triangle material (render: index
    into the exported material list; Col: surface id).
    transform: optional 4x4 (float64) applied to the Z-up positions before
    converting back to RW space (object transform with the import scale
    divided out); None keeps the stored coordinates bit-exact.
    """
    if hasattr(me, "calc_loop_triangles"):
        me.calc_loop_triangles()
    lts = me.loop_triangles
    k = len(lts)
    lt_verts = np.empty(3 * k, np.int32)
    lt_loops = np.empty(3 * k, np.int32)
    lt_poly = np.empty(k, np.int32)
    lt_mat = np.empty(k, np.int32)
    lts.foreach_get("vertices", lt_verts)
    lts.foreach_get("loops", lt_loops)
    lts.foreach_get("polygon_index", lt_poly)
    lts.foreach_get("material_index", lt_mat)

    nv = len(me.vertices)
    co = np.empty(nv * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(nv, 3)
    if transform is not None:
        t = np.asarray(transform, np.float64)
        co = (co.astype(np.float64) @ t[:3, :3].T + t[:3, 3]).astype(np.float32)
    rw_pos = zup_to_rw(co)

    slot_values = np.asarray(slot_values, np.int64)
    if slot_values.size == 0:
        slot_values = np.zeros(1, np.int64)
    tri_material = slot_values[np.clip(lt_mat, 0, slot_values.size - 1)]

    colors = None
    if want_colors:
        ca = me.color_attributes.get(PRELIT)
        if ca is None and len(me.color_attributes):
            ca = me.color_attributes[0]
        if ca is not None:
            n = len(ca.data)
            vals = np.empty(n * 4, np.float32)
            ca.data.foreach_get("color_srgb", vals)
            vals = np.clip(np.round(vals.reshape(n, 4) * 255.0), 0, 255).astype(np.uint8)
            colors = vals[lt_verts] if ca.domain == "POINT" else vals[lt_loops]
        else:
            colors = np.full((3 * k, 4), 255, np.uint8)

    uvs = None
    if want_uvs:
        if me.uv_layers:
            layer = me.uv_layers.get(UVMAP) or me.uv_layers.active or me.uv_layers[0]
            n = len(layer.data)
            ed = np.empty(n * 2, np.float32)
            layer.data.foreach_get("uv", ed)
            ed = ed.reshape(n, 2)
            ru, du = _attr_values(me, RAW_U, 1, np.float32, "value")
            rv, dv = _attr_values(me, RAW_V, 1, np.float32, "value")
            raw = None
            if ru is not None and rv is not None and du == dv == "CORNER":
                raw = np.stack([ru, rv], axis=1)
            uvs = restore_uvs(ed[lt_loops], raw[lt_loops] if raw is not None else None)
        else:
            uvs = np.zeros((3 * k, 2), np.float32)

    weights = {}
    for i, key in enumerate(weight_keys):
        w, dom = _attr_values(me, f"{WEIGHT_PREFIX}{i}", 1, np.float32, "value")
        if w is not None and dom == "POINT":
            weights[tuple(key)] = w

    flags, dom = _attr_values(me, SECTOR_FLAGS, 1, np.int32, "value")
    tri_flags = None
    if flags is not None and dom == "FACE":
        tri_flags = flags.astype(np.uint32)[lt_poly] & ~np.uint32(1)

    return mesh_from_corners(
        rw_pos,
        lt_verts,
        tri_material,
        corner_colors=colors,
        corner_uvs=uvs,
        point_weights=weights,
        tri_sector_flags=tri_flags,
    )


def weight_keys_of(obj) -> list:
    try:
        return [tuple(k) for k in json.loads(obj.madagascar_bsp.weight_keys_json or "[]")]
    except ValueError:
        return []
