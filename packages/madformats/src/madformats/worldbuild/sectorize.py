"""Partition a WorldMesh into an RW plane/atomic sector tree.

RW's own world builder (rtimport) is not in the available source, so this
is a reimplementation that produces trees with the same properties as the
shipped BSPs (see scripts/bsp_sector_stats.py):

- axis-aligned planes; a triangle is never cut, it goes to the side its
  bounding box centre is on, which makes neighbouring sectors overlap
  (right_value <= value <= left_value, rpWORLDSECTORSOVERLAP)
- empty space around the geometry of a node is carved off first, giving the
  many empty leaves the shipped files have
- splits are chosen by a surface-area heuristic sweep with an overlap penalty
- leaves respect a polygon limit, the u16 vertex index limit, the RW
  material window (matListWindowBase + 0..255) and an optional size limit
"""

from dataclasses import dataclass, field

import numpy as np

from madformats.worldbuild.model import WorldMesh

U16_MAX = 0xFFFF
MATERIAL_WINDOW = 256


@dataclass
class BuildParams:
    max_polygons: int = 1600
    """Leaves with more triangles are split (RtWorldImportParameters.maxWorldSectorPolygons)."""
    max_sector_size: float = float("inf")
    """Leaves wider than this on any axis are split (worldSectorMaxSize)."""
    empty_cut_fraction: float = 0.25
    """Carve off empty space when it spans more than this fraction of a node."""
    max_overlap_fraction: float = 0.5
    """Splits whose overlap exceeds this fraction of the node are only a last resort."""
    overlap_penalty: float = 2.0
    max_depth: int = 60
    split_material_window: bool = True
    """Keep each leaf's material span below 256 (render worlds)."""

    @classmethod
    def defaults_for(cls, variant: str | None) -> "BuildParams":
        """Defaults matched to the shipped files of each BSP variant."""
        if variant == "Col":
            # shipped Col leaves: 1531..4080 triangles
            return cls(max_polygons=4096, split_material_window=False)
        if variant == "Sky":
            # shipped Sky worlds are a single atomic sector
            return cls(max_polygons=U16_MAX, empty_cut_fraction=1.0)
        # Opaque/Trans/NoShadow/YonIgnore: median ~800, max ~2250 triangles
        return cls(max_polygons=1600)


@dataclass
class Leaf:
    tri_idx: np.ndarray  # ascending global triangle indices
    inf: tuple[float, float, float]  # loose (node) box
    sup: tuple[float, float, float]


@dataclass
class Split:
    axis: int  # 0 x, 1 y, 2 z
    value: float
    left_value: float
    right_value: float
    left: "Leaf | Split"
    right: "Leaf | Split"


@dataclass
class SectorTreeStats:
    leaves: int = 0
    empty_leaves: int = 0
    splits: int = 0
    max_depth: int = 0
    max_leaf_tris: int = 0
    forced_leaves: list[str] = field(default_factory=list)


def _box_area(lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    d = np.maximum(hi - lo, 0.0)
    return d[..., 0] * d[..., 1] + d[..., 1] * d[..., 2] + d[..., 2] * d[..., 0]


class _Sectorizer:
    def __init__(self, mesh: WorldMesh, params: BuildParams, is_collision: bool):
        self.p = params
        self.is_collision = is_collision
        pos = mesh.positions.astype(np.float64)
        tri_pos = pos[mesh.tris]  # (M, 3, 3)
        self.tmin = tri_pos.min(axis=1)
        self.tmax = tri_pos.max(axis=1)
        self.tmid = (self.tmin + self.tmax) * 0.5
        self.tris = mesh.tris
        self.mat = mesh.tri_material
        # TFB sector flags are per sector: triangles with different flags
        # must not share a leaf, or the flags would spread to their neighbours
        flags = mesh.tri_sector_flags
        self.flags = flags if flags is not None and np.any(flags != flags[:1]) else None
        self.stats = SectorTreeStats()

    # -- leaf limits ------------------------------------------------------
    def _over_limits(self, idx: np.ndarray, lo: np.ndarray, hi: np.ndarray) -> str | None:
        n = len(idx)
        if n > self.p.max_polygons:
            return "polygons"
        if n * 3 > U16_MAX and len(np.unique(self.tris[idx])) > U16_MAX:
            return "vertices"
        if np.any(hi - lo > self.p.max_sector_size):
            return "size"
        if (
            self.p.split_material_window
            and not self.is_collision
            and n
            and int(self.mat[idx].max() - self.mat[idx].min()) >= MATERIAL_WINDOW
        ):
            return "material window"
        if self.flags is not None and n and np.any(self.flags[idx] != self.flags[idx[0]]):
            return "sector flags"
        return None

    # -- build ------------------------------------------------------------
    def build(self, idx: np.ndarray, inf: np.ndarray, sup: np.ndarray, depth: int):
        self.stats.max_depth = max(self.stats.max_depth, depth)
        n = len(idx)
        if n == 0:
            return self._leaf(idx, inf, sup)

        lo = self.tmin[idx].min(axis=0)
        hi = self.tmax[idx].max(axis=0)
        reason = self._over_limits(idx, lo, hi)

        if depth >= self.p.max_depth:
            if reason:
                self.stats.forced_leaves.append(f"depth limit with {reason} exceeded")
            return self._leaf(idx, inf, sup)

        cut = self._empty_cut(inf, sup, lo, hi)
        if cut is not None:
            axis, value, empty_left = cut
            l_sup = sup.copy()
            l_sup[axis] = value
            r_inf = inf.copy()
            r_inf[axis] = value
            empty = idx[:0]
            if empty_left:
                left = self._leaf(empty, inf, l_sup)
                right = self.build(idx, r_inf, sup, depth + 1)
            else:
                left = self.build(idx, inf, l_sup, depth + 1)
                right = self._leaf(empty, r_inf, sup)
            self.stats.splits += 1
            return Split(axis, value, value, value, left, right)

        if reason is None:
            return self._leaf(idx, inf, sup)

        if reason == "sector flags":
            axis, value, left_mask = self._split_by_flags(idx)
        else:
            axis, value, left_mask = self._choose_split(idx, inf, sup, reason)
        l_idx = idx[left_mask]
        r_idx = idx[~left_mask]
        left_value = max(value, float(self.tmax[l_idx, axis].max()))
        right_value = min(value, float(self.tmin[r_idx, axis].min()))
        # Keep plane values inside the node, as the shipped files do.
        left_value = min(left_value, float(sup[axis]))
        right_value = max(right_value, float(inf[axis]))

        l_sup = sup.copy()
        l_sup[axis] = left_value
        r_inf = inf.copy()
        r_inf[axis] = right_value
        self.stats.splits += 1
        return Split(
            axis,
            value,
            left_value,
            right_value,
            self.build(l_idx, inf, l_sup, depth + 1),
            self.build(r_idx, r_inf, sup, depth + 1),
        )

    def _split_by_flags(self, idx):
        """Separate the triangles of one sector-flag value from the rest.

        The two groups may interleave in space; sectors may overlap, so the
        plane values simply grow to cover each side. The axis is the one on
        which the groups' centres lie furthest apart.
        """
        f = self.flags[idx]
        values, counts = np.unique(f, return_counts=True)
        group = f == values[np.argmin(counts)]  # the rarer flag value
        mids = self.tmid[idx]
        ca, cb = mids[group].mean(axis=0), mids[~group].mean(axis=0)
        axis = int(np.argmax(np.abs(ca - cb)))
        value = float((ca[axis] + cb[axis]) * 0.5)
        left_mask = group if ca[axis] <= cb[axis] else ~group
        return axis, value, left_mask

    def _leaf(self, idx, inf, sup) -> Leaf:
        self.stats.leaves += 1
        if len(idx) == 0:
            self.stats.empty_leaves += 1
        self.stats.max_leaf_tris = max(self.stats.max_leaf_tris, len(idx))
        return Leaf(np.sort(idx), tuple(map(float, inf)), tuple(map(float, sup)))  # type: ignore[arg-type]

    def _empty_cut(self, inf, sup, lo, hi):
        size = sup - inf
        best = None
        best_frac = self.p.empty_cut_fraction
        for axis in range(3):
            if size[axis] <= 0:
                continue
            gap_lo = (lo[axis] - inf[axis]) / size[axis]
            gap_hi = (sup[axis] - hi[axis]) / size[axis]
            if gap_lo > best_frac:
                best_frac, best = gap_lo, (axis, float(lo[axis]), True)
            if gap_hi > best_frac:
                best_frac, best = gap_hi, (axis, float(hi[axis]), False)
        return best

    def _choose_split(self, idx, inf, sup, reason):
        """SAH sweep over triangle centres on every axis."""
        n = len(idx)
        tmin = self.tmin[idx]
        tmax = self.tmax[idx]
        mids = self.tmid[idx]
        size = np.maximum(sup - inf, 1e-12)

        best = None  # (cost, axis, value, left_mask)
        fallback = None
        for axis in range(3):
            order = np.argsort(mids[:, axis], kind="stable")
            m_sorted = mids[order, axis]
            lo_s, hi_s = tmin[order], tmax[order]
            pmin = np.minimum.accumulate(lo_s, axis=0)
            pmax = np.maximum.accumulate(hi_s, axis=0)
            smin = np.minimum.accumulate(lo_s[::-1], axis=0)[::-1]
            smax = np.maximum.accumulate(hi_s[::-1], axis=0)[::-1]

            k = np.arange(1, n)  # left gets the first k triangles
            valid = m_sorted[k - 1] < m_sorted[k]
            if not valid.any():
                continue
            k = k[valid]
            values = (m_sorted[k - 1] + m_sorted[k]) * 0.5
            left_value = np.maximum(values, pmax[k - 1, axis])
            right_value = np.minimum(values, smin[k, axis])
            overlap = (left_value - right_value) / size[axis]

            cost = k * _box_area(pmin[k - 1], pmax[k - 1]) + (n - k) * _box_area(
                smin[k], smax[k]
            )
            cost = cost / max(float(_box_area(inf, sup)), 1e-12)
            cost = cost * (1.0 + self.p.overlap_penalty * overlap)
            if reason == "size":
                # the node is too large: favour cutting its widest axis
                cost = cost / (1.0 + (sup[axis] - inf[axis]) / size.max())

            ok = overlap <= self.p.max_overlap_fraction
            for pool, mask in (("best", ok), ("fallback", ~ok)):
                if not mask.any():
                    continue
                j = int(np.argmin(np.where(mask, cost, np.inf)))
                cand = (float(cost[j]), axis, float(values[j]), order, int(k[j]))
                if pool == "best" and (best is None or cand[0] < best[0]):
                    best = cand
                if pool == "fallback" and (fallback is None or cand[0] < fallback[0]):
                    fallback = cand

        chosen = best or fallback
        if chosen is None:
            # Every centre coincides: split by count, 100% overlapping.
            axis = int(np.argmax(sup - inf))
            order = np.arange(n)
            kk = n // 2
            value = float(mids[0, axis])
            self.stats.forced_leaves.append(f"coincident split ({reason})")
        else:
            _, axis, value, order, kk = chosen

        left_mask = np.zeros(n, dtype=bool)
        left_mask[order[:kk]] = True
        return axis, value, left_mask


def build_sector_tree(
    mesh: WorldMesh,
    params: BuildParams,
    is_collision: bool,
    world_inf: np.ndarray | None = None,
    world_sup: np.ndarray | None = None,
):
    """Returns (root Leaf|Split, world_inf, world_sup, stats)."""
    s = _Sectorizer(mesh, params, is_collision)
    idx = np.arange(mesh.num_triangles, dtype=np.int64)
    if world_inf is None or world_sup is None:
        if mesh.num_triangles:
            world_inf = s.tmin.min(axis=0)
            world_sup = s.tmax.max(axis=0)
        else:
            world_inf = np.zeros(3)
            world_sup = np.zeros(3)
    root = s.build(idx, np.asarray(world_inf, float), np.asarray(world_sup, float), 0)
    return root, world_inf, world_sup, s.stats
