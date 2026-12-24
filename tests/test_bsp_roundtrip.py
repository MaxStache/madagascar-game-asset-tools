"""Parsing and re-writing every stock BSP / TXD must reproduce the file exactly."""

import io
from pathlib import Path

import pytest

from madformats.bsp import load_bsp
from madformats.sections import (
    RW_AtomicSector,
    RW_TFB_SectorExtFE,
    RW_TFB_TFBMaterial,
    RW_TFB_WorldExtB0,
)
from madformats.txd import load_txd


def _rewrite(obj) -> bytes:
    buf = io.BytesIO()
    obj.write(buf, obj.header.library_id_stamp)
    return buf.getvalue()


@pytest.mark.gamedata
def test_every_bsp_roundtrips_byte_identical(levels_dir: Path) -> None:
    paths = sorted(levels_dir.glob("*/*.bsp"))
    assert paths, "no BSPs found"
    bad = [p.name for p in paths if _rewrite(load_bsp(p)) != p.read_bytes()]
    assert not bad, f"{len(bad)}/{len(paths)} BSPs differ: {bad[:10]}"


@pytest.mark.gamedata
def test_every_txd_roundtrips_byte_identical(levels_dir: Path) -> None:
    paths = sorted(levels_dir.glob("*/*.txd"))
    assert paths, "no TXDs found"
    bad = [p.name for p in paths if _rewrite(load_txd(p)) != p.read_bytes()]
    assert not bad, f"{len(bad)}/{len(paths)} TXDs differ: {bad[:10]}"


@pytest.mark.gamedata
def test_tfb_chunks_are_fully_typed(levels_dir: Path) -> None:
    """The TFB world/sector/material chunks parse without leftover bytes."""
    for path in sorted(levels_dir.glob("*/*.bsp")):
        world = load_bsp(path)
        for child in world.extension.children:
            if isinstance(child, RW_TFB_WorldExtB0):
                assert child.trailing == b"", path.name
        for mat in world.material_list.materials:
            for child in mat.extension.children:
                if isinstance(child, RW_TFB_TFBMaterial):
                    assert child.is_typed and child.trailing == b"", path.name
        for sector in world.collect_atomic_sectors():
            assert isinstance(sector, RW_AtomicSector)
            fe = [c for c in sector.extension.children if isinstance(c, RW_TFB_SectorExtFE)]
            assert len(fe) == 1 and fe[0].trailing == b"", path.name
            assert (fe[0].sectorFlags & 1) == int(bool(sector.struct.triangles)), path.name
            for ws in fe[0].weightSets:
                assert all(vi < len(sector.struct.vertices) for vi in ws.vertexIndices), path.name
