"""Structural checks for a built RW_World (used by tests and exporters)."""

from collections import Counter

from madformats.sections.ATOMICSECT_0009 import RW_AtomicSector
from madformats.sections.BINMESHPLUGIN_050E import (
    RW_BinMeshPlugin,
    RW_BinMeshPlugin_Flags,
)
from madformats.sections.COLLISIONPLG_011D import RW_CollisionPlugin
from madformats.sections.COLLTREE_002C import (
    RW_CollTreeStruct,
    rpCOLLSECTOR_CONTENTS_SPLIT,
)
from madformats.sections.PLANESECT_000A import RW_PlaneSector
from madformats.sections.TFB.TFBSECTOR_800000FE import RW_TFB_SectorExtFE
from madformats.sections.WORLD_000B import RW_World
from madformats.worldbuild.tristrip import canonical, decode_strip

_EPS = 1e-3


def _child(sector, cls):
    return next((c for c in sector.extension.children if isinstance(c, cls)), None)


def validate_world(world: RW_World, is_collision: bool | None = None) -> list[str]:
    """Returns a list of problems; empty means the world is consistent."""
    problems: list[str] = []
    sectors: list[RW_AtomicSector] = world.collect_atomic_sectors()
    if is_collision is None:
        is_collision = any(_child(s, RW_CollisionPlugin) for s in sectors)

    ws = world.struct
    if ws.numAtomicSectors != len(sectors):
        problems.append(f"numAtomicSectors {ws.numAtomicSectors} != {len(sectors)}")
    if ws.numTriangles != sum(len(s.struct.triangles) for s in sectors):
        problems.append("numTriangles does not match the sectors")
    if ws.numVertices != sum(len(s.struct.vertices) for s in sectors):
        problems.append("numVertices does not match the sectors")
    if ws.rootIsWorldSector != int(isinstance(world.root_sector, RW_AtomicSector)):
        problems.append("rootIsWorldSector is wrong")

    nmat = len(world.material_list.materials)
    for i, s in enumerate(sectors):
        problems.extend(f"sector {i}: {p}" for p in _check_sector(s, nmat, is_collision))

    planes = [0]
    _check_planes(world.root_sector, problems, planes)
    if ws.numPlaneSectors != planes[0]:
        problems.append(f"numPlaneSectors {ws.numPlaneSectors} != {planes[0]}")
    return problems


def _sector_extent(node, axis: int) -> tuple[float, float] | None:
    """(min, max) of all vertices below node on axis, None if empty."""
    if isinstance(node, RW_AtomicSector):
        vs = node.struct.vertices
        if not vs:
            return None
        coords = [(v.x, v.y, v.z)[axis] for v in vs]
        return min(coords), max(coords)
    a = _sector_extent(node.left_child, axis)
    b = _sector_extent(node.right_child, axis)
    if a is None:
        return b
    if b is None:
        return a
    return min(a[0], b[0]), max(a[1], b[1])


def _check_planes(node, problems: list[str], count: list[int]) -> None:
    if isinstance(node, RW_AtomicSector):
        return
    assert isinstance(node, RW_PlaneSector)
    count[0] += 1
    ps = node.struct
    axis = ps.type.value // 4
    if not (ps.right_value <= ps.value <= ps.left_value):
        problems.append(f"plane: right {ps.right_value} <= value {ps.value} <= left {ps.left_value} violated")
    if bool(ps.left_is_atomic) != isinstance(node.left_child, RW_AtomicSector):
        problems.append("plane: left_is_atomic wrong")
    if bool(ps.right_is_atomic) != isinstance(node.right_child, RW_AtomicSector):
        problems.append("plane: right_is_atomic wrong")
    left = _sector_extent(node.left_child, axis)
    right = _sector_extent(node.right_child, axis)
    tol = _EPS * max(1.0, abs(ps.value))
    if left and left[1] > ps.left_value + tol:
        problems.append(f"plane: left geometry reaches {left[1]} > left_value {ps.left_value}")
    if right and right[0] < ps.right_value - tol:
        problems.append(f"plane: right geometry reaches {right[0]} < right_value {ps.right_value}")
    _check_planes(node.left_child, problems, count)
    _check_planes(node.right_child, problems, count)


def _check_sector(sector: RW_AtomicSector, nmat: int, is_collision: bool) -> list[str]:
    p: list[str] = []
    st = sector.struct
    nv, nt = len(st.vertices), len(st.triangles)
    if nv > 0xFFFF:
        p.append(f"{nv} vertices exceed u16")
    for t in st.triangles:
        if max(t.vertex1, t.vertex2, t.vertex3) >= nv:
            p.append("triangle index out of range")
            break
    if nv:
        lo = [min(getattr(v, a) for v in st.vertices) for a in "xyz"]
        hi = [max(getattr(v, a) for v in st.vertices) for a in "xyz"]
        if lo != [st.boxInf.x, st.boxInf.y, st.boxInf.z] or hi != [
            st.boxSup.x,
            st.boxSup.y,
            st.boxSup.z,
        ]:
            p.append("tight bounding box does not match the vertices")
    if nt and not is_collision:
        top = max(t.materialIndex for t in st.triangles) + st.matListWindowBase
        if top >= nmat:
            p.append(f"material {top} >= {nmat}")

    # bin mesh == the sector triangles (oriented, per material)
    bm = _child(sector, RW_BinMeshPlugin)
    if bm is None:
        p.append("no bin mesh")
    else:
        if bm.numIndices != sum(len(m.indices) for m in bm.meshes):
            p.append("bin mesh numIndices wrong")
        got: Counter = Counter()
        for m in bm.meshes:
            if bm.flags == RW_BinMeshPlugin_Flags.TRIANGLE_STRIP:
                tris = decode_strip(m.indices)
            else:
                ix = m.indices
                tris = [tuple(ix[i : i + 3]) for i in range(0, len(ix) - 2, 3)]
            got.update((canonical(t), m.materialIndex) for t in tris)  # type: ignore[arg-type]
        want: Counter = Counter()
        for t in st.triangles:
            tri = (t.vertex1, t.vertex2, t.vertex3)
            if len(set(tri)) < 3:
                continue  # RW drops index-degenerate triangles from bin meshes
            mat = 0 if is_collision else t.materialIndex + st.matListWindowBase
            want[(canonical(tri), mat)] += 1
        if got != want:
            p.append("bin mesh triangles differ from the sector triangles")

    cp = _child(sector, RW_CollisionPlugin)
    if is_collision and nt:
        if cp is None:
            p.append("collision sector without collision tree")
        else:
            p.extend(validate_colltree(cp.colltree.struct, st.vertices, st.triangles))

    fe = _child(sector, RW_TFB_SectorExtFE)
    if fe is None:
        p.append("no 0x800000FE extension")
    else:
        if (fe.sectorFlags & 1) != int(nt > 0):
            p.append("0x800000FE geometry flag wrong")
        for w in fe.weightSets:
            if any(vi >= nv for vi in w.vertexIndices):
                p.append("weight set vertex index out of range")
    return p


def validate_colltree(tree: RW_CollTreeStruct, vertices, triangles) -> list[str]:
    """Every triangle in exactly one leaf, and inside that leaf's bounds."""
    p: list[str] = []
    n = len(triangles)
    if tree.numEntries != n:
        return [f"colltree numEntries {tree.numEntries} != {n} triangles"]
    if tree.flags.rpCOLLTREE_USEMAP:
        if sorted(tree.map) != list(range(n)):
            return ["colltree map is not a permutation"]
        entry_tri = tree.map
    else:
        entry_tri = list(range(n))

    pts = [(v.x, v.y, v.z) for v in vertices]
    seen = [0] * n
    inf0 = [tree.boxInf.x, tree.boxInf.y, tree.boxInf.z]
    sup0 = [tree.boxSup.x, tree.boxSup.y, tree.boxSup.z]

    def check_leaf(start, count, inf, sup):
        for e in range(start, start + count):
            if e >= n:
                p.append("colltree leaf index out of range")
                return
            seen[e] += 1
            t = triangles[entry_tri[e]]
            for vi in (t.vertex1, t.vertex2, t.vertex3):
                for a in range(3):
                    c = pts[vi][a]
                    tol = _EPS * max(1.0, abs(c))
                    if c < inf[a] - tol or c > sup[a] + tol:
                        p.append("colltree triangle outside its leaf bounds")
                        return

    def visit_sector(sec, inf, sup):
        axis = sec.axis
        inf, sup = list(inf), list(sup)
        if sec.is_negative:
            sup[axis] = sec.value
        else:
            inf[axis] = sec.value
        if sec.contents == rpCOLLSECTOR_CONTENTS_SPLIT:
            visit_split(sec.index, inf, sup)
        else:
            check_leaf(sec.index, sec.contents, inf, sup)

    def visit_split(i, inf, sup):
        if i >= len(tree.splits):
            p.append("colltree split index out of range")
            return
        s = tree.splits[i]
        visit_sector(s.leftSector, inf, sup)
        visit_sector(s.rightSector, inf, sup)

    if tree.splits:
        visit_split(0, inf0, sup0)
    else:
        check_leaf(0, n, inf0, sup0)
    if p:
        return p[:5]
    if any(c != 1 for c in seen):
        p.append("colltree does not cover every triangle exactly once")
    return p
