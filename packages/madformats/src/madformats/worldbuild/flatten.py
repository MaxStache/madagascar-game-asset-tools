"""RW_World -> (WorldMesh, WorldTemplate)."""

import copy

import numpy as np

from madformats.sections.ATOMICSECT_0009 import RW_AtomicSector
from madformats.sections.COLLISIONPLG_011D import RW_CollisionPlugin
from madformats.sections.MATERIALEFFECTSPLUGIN_0120 import RW_MaterialEffectsPlugin
from madformats.sections.TFB.TFBSECTOR_800000D4 import RW_TFB_SectorExtD4
from madformats.sections.TFB.TFBSECTOR_800000FE import RW_TFB_SectorExtFE
from madformats.sections.WORLD_000B import RW_World
from madformats.worldbuild.model import WeightKey, WorldMesh, WorldTemplate


def _first(children, cls):
    for child in children:
        if isinstance(child, cls):
            return child
    return None


def template_from_world(world: RW_World) -> WorldTemplate:
    sectors = world.collect_atomic_sectors()
    is_collision = any(
        _first(s.extension.children, RW_CollisionPlugin) for s in sectors
    )
    sector_matfx = any(
        _first(s.extension.children, RW_MaterialEffectsPlugin) for s in sectors
    )
    d4 = next(
        (x for s in sectors if (x := _first(s.extension.children, RW_TFB_SectorExtD4))),
        None,
    )
    fe = next(
        (x for s in sectors if (x := _first(s.extension.children, RW_TFB_SectorExtFE))),
        None,
    )
    order: list[WeightKey] = []
    for s in sectors:
        fe_s = _first(s.extension.children, RW_TFB_SectorExtFE)
        for ws in fe_s.weightSets if fe_s else ():
            if ws.key not in order:
                order.append(ws.key)

    return WorldTemplate(
        stamp=world.header.library_id_stamp,
        world_flags=copy.deepcopy(world.struct.worldFlags),
        material_list=copy.deepcopy(world.material_list),
        world_extension=copy.deepcopy(world.extension),
        inverse_origin=copy.deepcopy(world.struct.inverseOrigin),
        struct_size=world.struct._struct_size or 0x40,
        is_collision=is_collision,
        sector_matfx=sector_matfx,
        d4=copy.deepcopy(d4),
        fe_version=fe.version if fe else 0x0F0F0003,
        fe_unknown04=fe.unknown04 if fe else 0,
        weight_order=order,
    )


def world_to_mesh(world: RW_World, weld: bool = True) -> tuple[WorldMesh, WorldTemplate]:
    """Flatten every atomic sector into one mesh.

    weld=True merges vertices that are bit-identical in every attribute
    (position, prelit colour, UV, animation weights), which joins the copies
    the sectorizer made at sector borders. Nothing is merged that differs in
    any bit, so no information is lost.
    """
    template = template_from_world(world)
    flags = world.struct.worldFlags
    sectors: list[RW_AtomicSector] = world.collect_atomic_sectors()

    pos_parts, col_parts, uv_parts = [], [], []
    tri_parts, mat_parts, flag_parts = [], [], []
    weight_entries: list[tuple[WeightKey, np.ndarray, np.ndarray]] = []
    offset = 0

    for sector in sectors:
        st = sector.struct
        nv = len(st.vertices)
        if nv:
            pos_parts.append(
                np.array([(v.x, v.y, v.z) for v in st.vertices], dtype=np.float32)
            )
            if flags.preLit:
                col_parts.append(
                    np.array(
                        [(c.r, c.g, c.b, c.a) for c in st.colors or []], dtype=np.uint8
                    ).reshape(nv, 4)
                )
            if st.uvs:
                uv_parts.append(
                    np.array([(t.u, t.v) for t in st.uvs], dtype=np.float32)
                )
        if st.triangles:
            t = np.array(
                [
                    (x.vertex1, x.vertex2, x.vertex3, x.materialIndex)
                    for x in st.triangles
                ],
                dtype=np.int64,
            )
            tri_parts.append(t[:, :3] + offset)
            base = 0 if template.is_collision else st.matListWindowBase
            mat_parts.append(t[:, 3] + base)

            fe = _first(sector.extension.children, RW_TFB_SectorExtFE)
            extra = (fe.sectorFlags & ~1) if fe else 0
            flag_parts.append(np.full(len(t), extra, dtype=np.uint32))
            for ws in fe.weightSets if fe else ():
                if ws.vertexIndices:
                    weight_entries.append(
                        (
                            ws.key,
                            np.asarray(ws.vertexIndices, dtype=np.int64) + offset,
                            np.asarray(ws.weights, dtype=np.float32),
                        )
                    )
        offset += nv

    n = offset
    positions = np.concatenate(pos_parts) if pos_parts else np.zeros((0, 3), np.float32)
    colors = np.concatenate(col_parts) if flags.preLit and col_parts else None
    uvs = np.concatenate(uv_parts) if uv_parts else None
    tris = np.concatenate(tri_parts) if tri_parts else np.zeros((0, 3), np.int64)
    tri_material = np.concatenate(mat_parts) if mat_parts else np.zeros(0, np.int64)
    tri_flags = np.concatenate(flag_parts) if flag_parts else np.zeros(0, np.uint32)

    weights: dict[WeightKey, np.ndarray] = {}
    for key, idx, w in weight_entries:
        arr = weights.setdefault(key, np.full(n, np.nan, dtype=np.float32))
        arr[idx] = w

    mesh = WorldMesh(
        positions=positions,
        tris=tris,
        tri_material=tri_material,
        colors=colors,
        uvs=uvs,
        weights=weights,
        tri_sector_flags=tri_flags if tri_flags.any() else None,
    )
    if weld:
        mesh = weld_mesh(mesh)
    mesh.validate()
    return mesh, template


def weld_mesh(mesh: WorldMesh) -> WorldMesh:
    """Merge bit-identical vertices; keeps first-occurrence vertex order."""
    n = mesh.num_vertices
    if n == 0:
        return mesh
    cols = [mesh.positions.view(np.uint32).reshape(n, 3)]
    if mesh.colors is not None:
        cols.append(mesh.colors.view(np.uint32).reshape(n, 1))
    if mesh.uvs is not None:
        cols.append(mesh.uvs.view(np.uint32).reshape(n, 2))
    for key in sorted(mesh.weights):
        cols.append(mesh.weights[key].view(np.uint32).reshape(n, 1))
    keys = np.ascontiguousarray(np.hstack(cols))

    _, first, inverse = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    inverse = inverse.reshape(-1)
    # Renumber unique rows by first occurrence so vertex order stays stable.
    order = np.argsort(first, kind="stable")
    rank = np.empty_like(order)
    rank[order] = np.arange(len(order))
    remap = rank[inverse]
    keep = first[order]

    return WorldMesh(
        positions=mesh.positions[keep],
        tris=remap[mesh.tris],
        tri_material=mesh.tri_material,
        colors=None if mesh.colors is None else mesh.colors[keep],
        uvs=None if mesh.uvs is None else mesh.uvs[keep],
        weights={k: w[keep] for k, w in mesh.weights.items()},
        tri_sector_flags=mesh.tri_sector_flags,
    )
