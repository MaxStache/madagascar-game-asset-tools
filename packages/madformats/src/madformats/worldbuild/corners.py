"""Glue between WorldMesh and editors that store attributes per face corner.

Editors (Blender) keep UVs per corner and may keep colours per corner, while a
RenderWare sector vertex carries all of them. ``mesh_from_corners`` splits
editor vertices wherever their corners disagree, and merges corners that agree
in every bit, giving the RW vertex list.

Axis conversion: RW worlds are Y-up, Blender is Z-up. The swizzle used is a
pure rotation (x, y, z) -> (x, -z, y), so it keeps triangle winding and every
bit of every coordinate (only signs change).
"""

import numpy as np

from madformats.worldbuild.model import WeightKey, WorldMesh


def rw_to_zup(p: np.ndarray) -> np.ndarray:
    p = np.asarray(p, dtype=np.float32)
    return np.stack([p[:, 0], -p[:, 2], p[:, 1]], axis=1)


def zup_to_rw(p: np.ndarray) -> np.ndarray:
    p = np.asarray(p, dtype=np.float32)
    return np.stack([p[:, 0], p[:, 2], -p[:, 1]], axis=1)


def flip_v(uv: np.ndarray) -> np.ndarray:
    """RW (top-left origin) <-> editor (bottom-left origin) UVs, in float32."""
    uv = np.asarray(uv, dtype=np.float32)
    return np.stack([uv[:, 0], np.float32(1.0) - uv[:, 1]], axis=1)


def restore_uvs(editor_uv: np.ndarray, raw_uv: np.ndarray | None) -> np.ndarray:
    """RW UVs from editor UVs. Where the editor UV is still exactly the flip of
    the stored raw value, the raw value is used, so untouched UVs keep every
    bit (1 - (1 - v) is not always v in float32)."""
    flipped = flip_v(editor_uv)
    if raw_uv is None:
        return flipped
    raw_uv = np.asarray(raw_uv, dtype=np.float32)
    same = (flip_v(raw_uv).view(np.uint32) == np.asarray(editor_uv, np.float32).view(np.uint32)).all(axis=1)
    out = flipped.copy()
    out[same] = raw_uv[same]
    return out


def mesh_from_corners(
    point_positions: np.ndarray,
    corner_vertex: np.ndarray,
    tri_material: np.ndarray,
    corner_colors: np.ndarray | None = None,
    corner_uvs: np.ndarray | None = None,
    point_weights: dict[WeightKey, np.ndarray] | None = None,
    tri_sector_flags: np.ndarray | None = None,
) -> WorldMesh:
    """Build a WorldMesh from triangles given as 3 corners each.

    point_positions: (P, 3) float32 in RW space; corner_vertex: (3M,) indices
    into it; corner_colors (3M, 4) uint8; corner_uvs (3M, 2) float32 (RW
    convention); point_weights: key -> (P,) float32, NaN = not in set.
    """
    point_positions = np.ascontiguousarray(point_positions, dtype=np.float32)
    corner_vertex = np.asarray(corner_vertex, dtype=np.int64)
    m = corner_vertex.shape[0] // 3
    weights = point_weights or {}
    keys = sorted(weights)

    cols = [point_positions[corner_vertex].view(np.uint32)]
    if corner_colors is not None:
        c = np.ascontiguousarray(corner_colors, dtype=np.uint8)
        cols.append(c.view(np.uint32).reshape(-1, 1))
    if corner_uvs is not None:
        cols.append(np.ascontiguousarray(corner_uvs, dtype=np.float32).view(np.uint32))
    for k in keys:
        w = np.ascontiguousarray(weights[k], dtype=np.float32)[corner_vertex]
        # every NaN means "absent": give them one bit pattern so they merge
        bits = w.view(np.uint32).copy()
        bits[np.isnan(w)] = 0x7FC00000
        cols.append(bits.reshape(-1, 1))
    table = np.hstack(cols) if m else np.zeros((0, len(cols)), np.uint32)

    if m:
        _, first, inverse = np.unique(table, axis=0, return_index=True, return_inverse=True)
        inverse = inverse.reshape(-1)
        order = np.argsort(first, kind="stable")  # first-use order
        rank = np.empty_like(order)
        rank[order] = np.arange(order.size)
        rows = first[order]
        tris = rank[inverse].reshape(-1, 3)
    else:
        rows = np.zeros(0, np.int64)
        tris = np.zeros((0, 3), np.int64)

    src_vertex = corner_vertex[rows]
    out_weights = {}
    for k in keys:
        w = np.asarray(weights[k], dtype=np.float32)[src_vertex].copy()
        w[np.isnan(w)] = np.nan
        out_weights[k] = w

    return WorldMesh(
        positions=point_positions[src_vertex].copy(),
        tris=tris.astype(np.int64),
        tri_material=np.asarray(tri_material, dtype=np.int64).reshape(-1),
        colors=np.asarray(corner_colors, np.uint8)[rows].copy() if corner_colors is not None else None,
        uvs=np.asarray(corner_uvs, np.float32)[rows].copy() if corner_uvs is not None else None,
        weights=out_weights,
        tri_sector_flags=(
            np.asarray(tri_sector_flags, dtype=np.uint32).reshape(-1)
            if tri_sector_flags is not None
            else None
        ),
    )
