"""Editable, sector-free representation of a RenderWare world (BSP).

A ``WorldMesh`` is one flat triangle mesh: everything that lived on vertices
or triangles of the atomic sectors, with the sector tree thrown away. It is
what an editor (e.g. Blender) works on. ``WorldTemplate`` carries the parts
of the file that are not geometry, so ``mesh_to_world`` can rebuild a complete
world from the two.
"""

from dataclasses import dataclass, field

import numpy as np

from madformats.lib.rw_basics import RwV3d
from madformats.sections.EXTENSION_0003 import RW_Extension
from madformats.sections.MATLIST_0008 import RW_MaterialList
from madformats.sections.shared.worldflags import RpWorldFlags
from madformats.sections.TFB.TFBSECTOR_800000D4 import RW_TFB_SectorExtD4

# (version, unknown04, animId) of a TFB per-vertex weight set (0x800000FE)
WeightKey = tuple[int, int, int]

VARIANTS = ("Opaque", "Trans", "Sky", "NoShadow", "YonIgnore", "Col")


def variant_from_name(name: str) -> str | None:
    """'4_golf_21_Col.bsp' -> 'Col'. None if the suffix is not a known variant."""
    stem = name.rsplit(".", 1)[0]
    suffix = stem.rsplit("_", 1)[-1]
    return suffix if suffix in VARIANTS else None


@dataclass
class WorldMesh:
    """Flat world geometry. Arrays are parallel per vertex / per triangle."""

    positions: np.ndarray  # (N, 3) float32, RW world space
    tris: np.ndarray  # (M, 3) int64, vertex indices, RW winding
    # Render worlds: absolute index into the world material list.
    # Collision worlds: the collision surface id (the single material is
    # implied), stored by the game in RpTriangle.matIndex.
    tri_material: np.ndarray  # (M,) int64
    colors: np.ndarray | None = None  # (N, 4) uint8 prelit RGBA
    uvs: np.ndarray | None = None  # (N, 2) float32
    # TFB vertex-animation weights per weight-set key; NaN = vertex not in set.
    weights: dict[WeightKey, np.ndarray] = field(default_factory=dict)
    # Extra 0x800000FE sector flag bits (bit 0 excluded) of the sector each
    # triangle came from; OR-ed into the flags of the sector it lands in.
    tri_sector_flags: np.ndarray | None = None  # (M,) uint32

    @property
    def num_vertices(self) -> int:
        return int(self.positions.shape[0])

    @property
    def num_triangles(self) -> int:
        return int(self.tris.shape[0])

    def validate(self) -> None:
        n, m = self.num_vertices, self.num_triangles
        if self.positions.shape != (n, 3):
            raise ValueError("positions must be (N, 3)")
        if self.tris.shape != (m, 3):
            raise ValueError("tris must be (M, 3)")
        if self.tri_material.shape != (m,):
            raise ValueError("tri_material must be (M,)")
        if m and (self.tris.min() < 0 or self.tris.max() >= n):
            raise ValueError("triangle references a vertex out of range")
        if self.colors is not None and self.colors.shape != (n, 4):
            raise ValueError("colors must be (N, 4)")
        if self.uvs is not None and self.uvs.shape != (n, 2):
            raise ValueError("uvs must be (N, 2)")
        for key, w in self.weights.items():
            if w.shape != (n,):
                raise ValueError(f"weights {key} must be (N,)")
        if self.tri_sector_flags is not None and self.tri_sector_flags.shape != (m,):
            raise ValueError("tri_sector_flags must be (M,)")
        if m and (self.tri_material.min() < 0 or self.tri_material.max() > 0xFFFF):
            raise ValueError("tri_material must fit in u16")


@dataclass
class WorldTemplate:
    """Everything of a world that is not per-vertex / per-triangle data."""

    stamp: int
    world_flags: RpWorldFlags
    material_list: RW_MaterialList
    world_extension: RW_Extension = field(default_factory=RW_Extension)
    inverse_origin: RwV3d = field(default_factory=lambda: RwV3d(-0.0, -0.0, -0.0))
    struct_size: int = 0x40
    is_collision: bool = False
    # matfx "atomic" extension (matFXEnabled=1) on non-empty render sectors
    sector_matfx: bool = True
    d4: RW_TFB_SectorExtD4 | None = field(default_factory=RW_TFB_SectorExtD4)
    fe_version: int = 0x0F0F0003
    fe_unknown04: int = 0
    # order weight sets appear in, so rebuilt sectors list them the same way
    weight_order: list[WeightKey] = field(default_factory=list)
