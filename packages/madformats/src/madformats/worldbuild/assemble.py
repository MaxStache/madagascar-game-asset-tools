"""(WorldMesh, WorldTemplate) -> RW_World: sectors, bin meshes, collision."""

import copy
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from madformats.lib.rw_basics import (
    RW_UV,
    RW_Axis_Type,
    RW_Triangle,
    RWColor32,
    RWHeader,
    RwV3d,
)
from madformats.lib.rwConstants import RWSectionType
from madformats.sections.ATOMICSECT_0009 import RW_AtomicSector, RW_AtomicSector_Struct
from madformats.sections.BINMESHPLUGIN_050E import (
    RW_BinMeshPlugin,
    RW_BinMeshPlugin_Flags,
    RW_BinMeshPlugin_Mesh,
)
from madformats.sections.COLLISIONPLG_011D import RW_CollisionPlugin
from madformats.sections.EXTENSION_0003 import RW_Extension
from madformats.sections.MATERIALEFFECTSPLUGIN_0120 import (
    RW_MaterialEffectsPlugin,
    RW_MaterialEffectsPlugin_Variant,
)
from madformats.sections.PLANESECT_000A import RW_PlaneSector, RW_PlaneSector_Struct
from madformats.sections.TFB.TFBSECTOR_800000D4 import RW_TFB_SectorExtD4
from madformats.sections.TFB.TFBSECTOR_800000FE import (
    RW_TFB_SectorExtFE,
    TFBVertexWeightSet,
)
from madformats.sections.WORLD_000B import RW_World, RW_World_Struct
from madformats.worldbuild.model import WorldMesh, WorldTemplate
from madformats.worldbuild.sectorize import (
    BuildParams,
    Leaf,
    SectorTreeStats,
    Split,
    build_sector_tree,
)
from madformats.worldbuild.tristrip import stripify

_AXIS = (RW_Axis_Type.rwPLANE_X, RW_Axis_Type.rwPLANE_Y, RW_Axis_Type.rwPLANE_Z)

ProgressFn = Callable[[int, int], None]


@dataclass
class BuildReport:
    tree: SectorTreeStats
    num_sectors: int = 0
    num_vertices: int = 0
    num_triangles: int = 0
    max_sector_vertices: int = 0
    warnings: list[str] = field(default_factory=list)


def mesh_to_world(
    mesh: WorldMesh,
    template: WorldTemplate,
    params: BuildParams | None = None,
    tristrip: bool | None = None,
    progress: ProgressFn | None = None,
) -> tuple[RW_World, BuildReport]:
    """Build a complete world. ``tristrip=None`` follows the world flags."""
    mesh.validate()
    params = params or BuildParams()
    flags = copy.deepcopy(template.world_flags)
    flags.sectorsOverlap = True  # RW always writes rpWORLDSECTORSOVERLAP
    if tristrip is not None:
        flags.triStrip = tristrip
    if template.is_collision:
        flags.textured = False
        flags.textured2 = False
        flags.numTexCoordSets = 0
    if flags.preLit and mesh.colors is None:
        raise ValueError("world is prelit but the mesh has no vertex colours")
    num_uv = flags.numTexCoordSets or (
        2 if flags.textured2 else (1 if flags.textured else 0)
    )
    if num_uv > 1:
        raise NotImplementedError("only one UV set is supported")
    if num_uv and mesh.uvs is None:
        raise ValueError("world is textured but the mesh has no UVs")
    nmat = len(template.material_list.materials)
    if not template.is_collision and mesh.num_triangles and mesh.tri_material.max() >= nmat:
        raise ValueError(
            f"triangle material {int(mesh.tri_material.max())} >= {nmat} materials"
        )

    root, w_inf, w_sup, tree_stats = build_sector_tree(
        mesh, params, template.is_collision
    )
    report = BuildReport(tree=tree_stats)
    builder = _SectorBuilder(mesh, template, flags, bool(num_uv), report, progress)
    root_sector = builder.convert(root)

    world = RW_World()
    world.header = RWHeader(
        type=RWSectionType.rwID_WORLD.value, library_id_stamp=template.stamp
    )
    ws = RW_World_Struct()
    ws._struct_size = template.struct_size
    ws.rootIsWorldSector = int(isinstance(root, Leaf))
    ws.inverseOrigin = copy.deepcopy(template.inverse_origin)
    ws.numTriangles = report.num_triangles
    ws.numVertices = report.num_vertices
    ws.numPlaneSectors = tree_stats.splits
    ws.numAtomicSectors = tree_stats.leaves
    ws.colSectorSize = 0
    ws.worldFlags = flags
    # world box = union of the tight boxes of non-empty sectors
    ws.boxMax = RwV3d(*map(float, w_sup))
    ws.boxMin = RwV3d(*map(float, w_inf))
    world.struct = ws
    world.material_list = copy.deepcopy(template.material_list)
    world.root_sector = root_sector
    world.extension = copy.deepcopy(template.world_extension)

    report.num_sectors = tree_stats.leaves
    report.warnings.extend(tree_stats.forced_leaves)
    return world, report


class _SectorBuilder:
    def __init__(self, mesh, template, flags, has_uv, report, progress):
        self.mesh: WorldMesh = mesh
        self.t: WorldTemplate = template
        self.flags = flags
        self.has_uv = has_uv
        self.report: BuildReport = report
        self.progress = progress
        self.done = 0
        self.weight_keys = list(template.weight_order) + [
            k for k in mesh.weights if k not in template.weight_order
        ]

    def convert(self, node):
        if isinstance(node, Leaf):
            sector = self._atomic(node)
            self.done += len(node.tri_idx)
            if self.progress:
                self.progress(self.done, self.mesh.num_triangles)
            return sector
        assert isinstance(node, Split)
        ps = RW_PlaneSector(worldFlags=self.flags)
        ps.struct = RW_PlaneSector_Struct(
            type=_AXIS[node.axis],
            value=node.value,
            left_is_atomic=int(isinstance(node.left, Leaf)),
            right_is_atomic=int(isinstance(node.right, Leaf)),
            left_value=node.left_value,
            right_value=node.right_value,
        )
        ps.left_child = self.convert(node.left)
        ps.right_child = self.convert(node.right)
        return ps

    def _atomic(self, leaf: Leaf) -> RW_AtomicSector:
        m, t = self.mesh, self.t
        idx = leaf.tri_idx
        st = RW_AtomicSector_Struct()
        sector = RW_AtomicSector(worldFlags=self.flags)
        sector.struct = st

        if len(idx) == 0:
            # Shipped empty sectors: point box at the centre of the node box.
            centre = [(a + b) * 0.5 for a, b in zip(leaf.inf, leaf.sup)]
            st.boxInf = RwV3d(*centre)
            st.boxSup = RwV3d(*centre)
            st.vertices, st.triangles = [], []
            st.colors = [] if self.flags.preLit else None
            st.uvs = [] if self.has_uv else None
            sector.extension = self._extensions(st, [], [], 0, None, idx)
            return sector

        tris = m.tris[idx]
        flat = tris.reshape(-1)
        uniq, first, inverse = np.unique(flat, return_index=True, return_inverse=True)
        order = np.argsort(first, kind="stable")  # vertices in first-use order
        rank = np.empty_like(order)
        rank[order] = np.arange(len(order))
        local = rank[inverse.reshape(-1)].reshape(-1, 3)
        gverts = uniq[order]
        if len(gverts) > 0xFFFF:
            raise ValueError(f"sector has {len(gverts)} vertices (> 65535)")

        pos = m.positions[gverts]
        st.vertices = [RwV3d(x, y, z) for x, y, z in pos.tolist()]
        st.colors = (
            [RWColor32(*c) for c in m.colors[gverts].tolist()]  # type: ignore[index]
            if self.flags.preLit
            else None
        )
        st.uvs = (
            [RW_UV(u=u, v=v) for u, v in m.uvs[gverts].tolist()]  # type: ignore[index]
            if self.has_uv
            else None
        )

        mats = m.tri_material[idx]
        base = 0 if t.is_collision else int(mats.min())
        rel = mats - base
        st.matListWindowBase = base
        st.triangles = [
            RW_Triangle(vertex1=a, vertex2=b, vertex3=c, materialIndex=mi)
            for (a, b, c), mi in zip(local.tolist(), rel.tolist())
        ]
        st.boxInf = RwV3d(*map(float, pos.min(axis=0)))
        st.boxSup = RwV3d(*map(float, pos.max(axis=0)))
        st.collSectorPresent = 0
        st.unused = 0

        self.report.num_vertices += len(gverts)
        self.report.num_triangles += len(idx)
        self.report.max_sector_vertices = max(
            self.report.max_sector_vertices, len(gverts)
        )

        # bin mesh groups by real material: Col worlds have one (index 0)
        bin_mat = np.zeros(len(idx), np.int64) if t.is_collision else mats
        sector.extension = self._extensions(
            st, local.tolist(), bin_mat.tolist(), len(idx), gverts, idx
        )
        return sector

    def _extensions(self, st, local_tris, bin_mat, ntris, gverts, idx) -> RW_Extension:
        t = self.t
        ext = RW_Extension()
        ext.children = [self._binmesh(local_tris, bin_mat)]
        if ntris:
            if t.is_collision:
                ext.children.append(
                    RW_CollisionPlugin.build_from_geo(
                        st.vertices, st.triangles, sort_triangles=False
                    )
                )
            elif t.sector_matfx:
                ext.children.append(
                    RW_MaterialEffectsPlugin(
                        variant=RW_MaterialEffectsPlugin_Variant.AtomicExtension,
                        matFXEnabled=1,
                    )
                )
        if t.d4 is not None:
            ext.children.append(copy.deepcopy(t.d4))
        else:
            ext.children.append(RW_TFB_SectorExtD4())
        ext.children.append(self._fe(ntris, gverts, idx))
        return ext

    def _binmesh(self, local_tris, bin_mat) -> RW_BinMeshPlugin:
        bm = RW_BinMeshPlugin()
        bm.meshes = []
        if not local_tris:
            bm.flags = RW_BinMeshPlugin_Flags.TRIANGLE_LIST
            bm.numMeshes = bm.numIndices = 0
            return bm
        groups: dict[int, list[tuple[int, int, int]]] = {}
        for tri, mi in zip(local_tris, bin_mat):  # first-appearance order
            groups.setdefault(mi, []).append(tuple(tri))  # type: ignore[arg-type]
        strip = self.flags.triStrip
        bm.flags = (
            RW_BinMeshPlugin_Flags.TRIANGLE_STRIP
            if strip
            else RW_BinMeshPlugin_Flags.TRIANGLE_LIST
        )
        for mi, tris in groups.items():
            mesh = RW_BinMeshPlugin_Mesh(materialIndex=mi)
            if strip:
                mesh.indices = stripify(tris)
            else:
                mesh.indices = [i for tri in tris for i in tri]
            mesh.numIndices = len(mesh.indices)
            if mesh.numIndices:
                bm.meshes.append(mesh)
        bm.numMeshes = len(bm.meshes)
        bm.numIndices = sum(x.numIndices for x in bm.meshes)
        return bm

    def _fe(self, ntris, gverts, idx) -> RW_TFB_SectorExtFE:
        t, m = self.t, self.mesh
        fe = RW_TFB_SectorExtFE(version=t.fe_version, unknown04=t.fe_unknown04)
        flags = 1 if ntris else 0
        if ntris and m.tri_sector_flags is not None:
            flags |= int(np.bitwise_or.reduce(m.tri_sector_flags[idx]))
        fe.sectorFlags = flags
        if ntris:
            for key in self.weight_keys:
                w = m.weights[key][gverts] if key in m.weights else None
                if w is None:
                    continue
                present = ~np.isnan(w)
                if not present.any():
                    continue
                local = np.nonzero(present)[0]
                fe.weightSets.append(
                    TFBVertexWeightSet(
                        version=key[0],
                        unknown04=key[1],
                        animId=key[2],
                        vertexIndices=local.tolist(),
                        weights=w[present].tolist(),
                    )
                )
        return fe
