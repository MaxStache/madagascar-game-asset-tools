"""World builder: flatten -> rebuild must keep every triangle and stay valid."""

import random
from collections import Counter
from pathlib import Path

import numpy as np
import pytest

from madformats.bsp import dumps_bsp, load_bsp, loads_bsp
from madformats.lib.rw_basics import RW_Triangle, RwV3d
from madformats.sections.COLLTREE_002C import RW_CollTreeStruct
from madformats.worldbuild import (
    BuildParams,
    WorldMesh,
    mesh_to_world,
    variant_from_name,
    world_to_mesh,
)
from madformats.worldbuild.tristrip import canonical, decode_strip, stripify
from madformats.worldbuild.validate import validate_world


def triangle_multiset(mesh: WorldMesh) -> Counter:
    """Sector-independent triangles keyed by every vertex attribute's bits."""
    cols = [mesh.positions.view(np.uint32)]
    if mesh.colors is not None:
        cols.append(mesh.colors.view(np.uint32).reshape(-1, 1))
    if mesh.uvs is not None:
        cols.append(mesh.uvs.view(np.uint32))
    for key in sorted(mesh.weights):
        cols.append(mesh.weights[key].view(np.uint32).reshape(-1, 1))
    vkeys = [tuple(r) for r in np.hstack(cols).tolist()] if mesh.num_vertices else []
    flags = (
        mesh.tri_sector_flags.tolist()
        if mesh.tri_sector_flags is not None
        else [0] * mesh.num_triangles
    )
    out: Counter = Counter()
    for (a, b, c), mat, fl in zip(mesh.tris.tolist(), mesh.tri_material.tolist(), flags):
        ka, kb, kc = vkeys[a], vkeys[b], vkeys[c]
        out[(min((ka, kb, kc), (kb, kc, ka), (kc, ka, kb)), mat, fl)] += 1
    return out


GOLF = ["3_golf_21_Sky", "4_golf_21_Col", "8_golf_21_Opaque", "9_golf_21_Trans"]


@pytest.mark.gamedata
@pytest.mark.parametrize("name", GOLF + ["8_World_Map_101_Opaque"])
def test_rebuild_keeps_triangles_and_is_valid(levels_dir: Path, name: str) -> None:
    path = next(levels_dir.glob(f"*/{name}.bsp"))
    original = load_bsp(path)
    mesh, template = world_to_mesh(original)

    world, report = mesh_to_world(
        mesh, template, BuildParams.defaults_for(variant_from_name(path.name))
    )
    assert report.warnings == []
    assert validate_world(world) == []

    reread = loads_bsp(dumps_bsp(world))
    mesh2, template2 = world_to_mesh(reread)
    assert triangle_multiset(mesh2) == triangle_multiset(mesh)
    assert template2.is_collision == template.is_collision
    assert dumps_bsp(reread) == dumps_bsp(world)


@pytest.mark.gamedata
def test_shipped_worlds_pass_the_validator(levels_dir: Path) -> None:
    for path in sorted(levels_dir.glob("golf/*.bsp")):
        assert validate_world(load_bsp(path)) == [], path.name


@pytest.mark.gamedata
def test_collision_world_respects_limits(levels_dir: Path) -> None:
    path = next(levels_dir.glob("*/4_golf_21_Col.bsp"))
    mesh, template = world_to_mesh(load_bsp(path))
    params = BuildParams.defaults_for("Col")
    world, _ = mesh_to_world(mesh, template, params)
    for sector in world.collect_atomic_sectors():
        assert len(sector.struct.triangles) <= params.max_polygons
        assert sector.struct.matListWindowBase == 0


def test_stripify_roundtrips_random_grid() -> None:
    rng = random.Random(1)
    w = 12
    tris = []
    for y in range(w):
        for x in range(w):
            a, b, c, d = y * (w + 1) + x, y * (w + 1) + x + 1, (y + 1) * (w + 1) + x, (y + 1) * (w + 1) + x + 1
            tris += [(a, b, c), (b, d, c)]
    rng.shuffle(tris)
    tris.append(tris[0])  # duplicate triangle
    tris.append((5, 5, 7))  # index-degenerate, dropped
    strip = stripify(tris)
    want = Counter(canonical(t) for t in tris if len(set(t)) == 3)
    assert Counter(canonical(t) for t in decode_strip(strip)) == want
    assert len(strip) < 3 * len(tris)  # actually strips something


def test_fast_colltree_equals_reference() -> None:
    rng = random.Random(7)
    verts, tris = [], []
    for _ in range(900):  # small local triangles, like real level geometry
        cx, cy, cz = rng.uniform(-500, 500), rng.uniform(-20, 20), rng.uniform(-500, 500)
        base = len(verts)
        for _ in range(3):
            verts.append(RwV3d(cx + rng.uniform(-8, 8), cy + rng.uniform(-2, 2), cz + rng.uniform(-8, 8)))
        tris.append(RW_Triangle(base, base + 1, base + 2, 0))  # type: ignore[call-arg]
    for sort in (True, False):
        a = RW_CollTreeStruct.build(verts, tris, sort_triangles=sort, fast=False)
        b = RW_CollTreeStruct.build(verts, tris, sort_triangles=sort, fast=True)
        assert a.pack_body() == b.pack_body()
        assert a.sort_map == b.sort_map


def test_build_from_scratch_mesh() -> None:
    """A world built from nothing but arrays (what an editor would export)."""
    from madformats.sections.MATERIAL_0007 import RW_Material
    from madformats.sections.MATLIST_0008 import RW_MaterialList
    from madformats.sections.shared.worldflags import RpWorldFlags
    from madformats.worldbuild import WorldTemplate

    g = 40
    xs, zs = np.meshgrid(np.arange(g + 1), np.arange(g + 1))
    positions = np.stack([xs.ravel() * 100.0, np.zeros(xs.size), zs.ravel() * 100.0], 1).astype(np.float32)
    tris = []
    for y in range(g):
        for x in range(g):
            a, b, c, d = y * (g + 1) + x, y * (g + 1) + x + 1, (y + 1) * (g + 1) + x, (y + 1) * (g + 1) + x + 1
            tris += [(a, c, b), (b, c, d)]
    tris_np = np.asarray(tris, np.int64)
    mats = RW_MaterialList()
    mats.materials = [RW_Material(), RW_Material()]
    mats.struct.materialIndices = [-1, -1]
    template = WorldTemplate(
        stamp=0x1C020016,
        world_flags=RpWorldFlags.decode(0x4001004D),
        material_list=mats,
    )
    mesh = WorldMesh(
        positions=positions,
        tris=tris_np,
        tri_material=(np.arange(len(tris)) % 2).astype(np.int64),
        colors=np.full((len(positions), 4), 255, np.uint8),
        uvs=positions[:, [0, 2]] / 100.0,
    )
    world, _ = mesh_to_world(mesh, template, BuildParams(max_polygons=500))
    assert validate_world(world) == []
    assert len(world.collect_atomic_sectors()) > 1
    reread, _ = world_to_mesh(loads_bsp(dumps_bsp(world)))
    assert triangle_multiset(reread) == triangle_multiset(mesh)


@pytest.mark.gamedata
def test_template_json_roundtrip_is_bit_exact(levels_dir: Path) -> None:
    from madformats.worldbuild.serialize import (
        chunk_to_bytes,
        material_from_b64,
        material_to_b64,
        template_from_json,
        template_to_json,
    )

    for path in sorted(levels_dir.glob("*/*.bsp")):
        world = load_bsp(path)
        mesh, template = world_to_mesh(world, weld=False)
        back = template_from_json(template_to_json(template))
        assert template_to_json(back) == template_to_json(template), path.name
        if path.parent.name == "golf":
            rebuilt_a, _ = mesh_to_world(mesh, template)
            rebuilt_b, _ = mesh_to_world(mesh, back)
            assert dumps_bsp(rebuilt_a) == dumps_bsp(rebuilt_b), path.name
        for mat in world.material_list.materials:
            stamp = world.header.library_id_stamp
            again = material_from_b64(material_to_b64(mat, stamp))
            assert chunk_to_bytes(again, stamp) == chunk_to_bytes(mat, stamp)


@pytest.mark.gamedata
def test_material_fields_roundtrip(levels_dir: Path) -> None:
    import copy

    from madformats.worldbuild.materials import (
        apply_material_fields,
        default_material,
        material_fields,
    )
    from madformats.worldbuild.serialize import chunk_to_bytes, material_from_b64

    seen = 0
    for path in sorted(levels_dir.glob("*/*.bsp")):
        world = load_bsp(path)
        stamp = world.header.library_id_stamp
        for mat in world.material_list.materials:
            before = chunk_to_bytes(mat, stamp)
            again = apply_material_fields(copy.deepcopy(mat), material_fields(mat))
            assert chunk_to_bytes(again, stamp) == before, path.name
            seen += 1
    assert seen > 1000

    # a changed field survives write + read
    mat = default_material()
    f = material_fields(mat)
    f.textured, f.texture_name, f.tfb_blend_mode, f.color = True, "Grass", 3, (1, 2, 3, 4)
    apply_material_fields(mat, f)
    from madformats.worldbuild.serialize import material_to_b64

    back = material_fields(material_from_b64(material_to_b64(mat, 0x1C020016)))
    assert (back.texture_name, back.tfb_blend_mode, back.color) == ("Grass", 3, (1, 2, 3, 4))


@pytest.mark.gamedata
@pytest.mark.parametrize("name", ["4_golf_21_Col", "8_golf_21_Opaque"])
def test_corner_roundtrip_is_exact(levels_dir: Path, name: str) -> None:
    """WorldMesh -> editor-style corners (Z-up, flipped V) -> WorldMesh."""
    from madformats.worldbuild.corners import (
        flip_v,
        mesh_from_corners,
        restore_uvs,
        rw_to_zup,
        zup_to_rw,
    )

    mesh, _ = world_to_mesh(load_bsp(next(levels_dir.glob(f"*/{name}.bsp"))))
    corner = mesh.tris.reshape(-1)
    zup = rw_to_zup(mesh.positions)
    uv_editor = flip_v(mesh.uvs[corner]) if mesh.uvs is not None else None
    back = mesh_from_corners(
        zup_to_rw(zup),
        corner,
        mesh.tri_material,
        corner_colors=mesh.colors[corner] if mesh.colors is not None else None,
        corner_uvs=(
            restore_uvs(uv_editor, mesh.uvs[corner]) if uv_editor is not None else None
        ),
        point_weights=mesh.weights,
        tri_sector_flags=mesh.tri_sector_flags,
    )
    assert triangle_multiset(back) == triangle_multiset(mesh)


@pytest.mark.gamedata
@pytest.mark.parametrize("name", ["9_World_Map_101_Trans", "8_Streetchase_feb27_Opaque"])
def test_rebuild_in_other_triangle_order_keeps_sector_flags(levels_dir: Path, name: str) -> None:
    """An editor hands triangles back in its own order; the tree changes, but
    the per-sector TFB flags must stay on the triangles that had them."""
    path = next(levels_dir.glob(f"*/{name}.bsp"))
    mesh, template = world_to_mesh(load_bsp(path))
    assert mesh.tri_sector_flags is not None and mesh.tri_sector_flags.any()
    perm = np.random.default_rng(1).permutation(mesh.num_triangles)
    shuffled = WorldMesh(
        mesh.positions,
        mesh.tris[perm],
        mesh.tri_material[perm],
        mesh.colors,
        mesh.uvs,
        mesh.weights,
        mesh.tri_sector_flags[perm],
    )
    world, _ = mesh_to_world(
        shuffled, template, BuildParams.defaults_for(variant_from_name(path.name))
    )
    assert validate_world(world) == []
    rebuilt, _ = world_to_mesh(loads_bsp(dumps_bsp(world)))
    assert triangle_multiset(rebuilt) == triangle_multiset(mesh)
