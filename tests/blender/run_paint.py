"""Headless Blender: the texture brush, over two BSPs and many materials.

    BLENDER_USER_RESOURCES=<scratch dir> blender -b --factory-startup \
        --python tests/blender/run_paint.py -- --zip <ext.zip> --level Levels/golf --out <dir>

Exits non-zero on failure.
"""

import argparse
import sys
import time
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from run_layers import check_file, get, slots

TEXTURE = "WATER_NEW1"


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", required=True)
    ap.add_argument("--level", required=True)
    ap.add_argument("--out", required=True)
    return ap.parse_args(argv)


def world(obj):
    m = np.array(obj.matrix_world)
    return get(obj.data.vertices, "co", 3, np.float32).reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]


def colors(obj):
    a = obj.data.color_attributes["prelit"]
    return get(a.data, "color_srgb", 4, np.float32).reshape(-1, 4)


def main() -> int:
    args = parse_args()
    level, out = Path(args.level).resolve(), Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.extensions.package_install_files(
        filepath=str(Path(args.zip).resolve()), repo="user_default", enable_on_install=True
    )
    from madformats.bsp import load_bsp
    from madformats.worldbuild import world_to_mesh
    from madformats.worldbuild.materials import material_fields

    paint = next(m for n, m in sys.modules.items() if n.endswith("madagascar_bsp.paint"))
    paths = [next(level.glob(f"*_{v}.bsp")) for v in ("NoShadow", "Opaque")]
    bpy.ops.import_scene.madagascar_bsp(
        directory=str(level) + "/", files=[{"name": p.name} for p in paths], merge_layers=False
    )
    for lc in bpy.context.view_layer.layer_collection.children[-1].children:
        lc.hide_viewport = False
    objs = [bpy.data.objects[p.stem] for p in paths]
    before = {
        o: (len(o.data.polygons), len(o.data.vertices), slots(o), colors(o), len(o.data.materials))
        for o in objs
    }
    names = {o: [m.name for m in o.data.materials] for o in objs}

    t = time.perf_counter()
    painter = paint.Painter(bpy.context, TEXTURE)
    print(f"[paint] start {time.perf_counter() - t:.2f} s")

    # a place where both maps have open ground and several materials
    near, surf = {}, {o: painter._surface(o.name) for o in objs}
    for o, s in surf.items():
        flat = s.open & (np.abs(s.normal[:, 2]) > 0.9)
        near[o] = np.unique(s.corner[np.repeat(flat, get(o.data.polygons, "loop_total"))])
    a, b = (surf[o].pos[near[o]] for o in objs)
    best, spot = 0, None
    for p in b[:: max(len(b) // 400, 1)]:
        n = [int((np.abs(q - p).max(1) < 4).sum()) for q in (a, b)]
        if min(n) > best:
            best, spot = min(n), p
    assert best > 10, "the two maps touch"
    p, normal, texture = painter.hit(spot + [0, 0, 1], (0, 0, -1))
    assert np.abs(p - spot).max() < 0.01 and abs(normal[2]) > 0.8

    print(f"[paint] ground: {sorted(painter.ground)}")
    assert {"grass6", "sand_a"} <= painter.ground and "bamboo_fence_1" not in painter.ground

    # the ground around is prepared before the stroke, so that the stroke is smooth
    t = time.perf_counter()
    painter.prepare(spot, normal, texture, 3.0)
    print(f"[paint] prepare {time.perf_counter() - t:.2f} s")
    prepared = [len(o.data.polygons) for o in objs]

    # one stroke over the border
    radius, ends = 3.0, (spot - [2, 0, 0], spot + [2, 0, 0])
    painter.begin(True, radius, 1.0, texture)
    times = []
    for i in range(12):
        t = time.perf_counter()
        q = [ends[0] + (ends[1] - ends[0]) * k / 12 for k in (i, i + 1)]
        painter.dab(*q, normal)
        times.append(time.perf_counter() - t)
    print(f"[paint] slowest dab {max(times):.2f} s, median {np.median(times):.3f} s")
    assert painter.end()
    assert prepared == [len(o.data.polygons) for o in objs], "no new faces during the stroke"
    seen = {}
    for o in objs:
        s = painter._surface(o.name)
        inside = paint._distance(s.pos, *ends) < radius * 0.45
        # no holes: every face of the ground in the middle of the brush has the layer
        ground = s.paintable(normal, painter.ground | {texture})
        hit = inside[s.corner].reshape(-1, 3).any(1) & ground
        assert not (hit & s.open).any(), f"{o.name}: ground without the layer"
        alpha = colors(o)[s.row, 3]
        d = paint._distance(s.row_pos, *ends)
        up = ground[s.row_face]
        assert (alpha[(d < radius * 0.45) & up] > 0.99).all(), "full strength inside"
        new = s.row >= before[o][1]
        assert (alpha[(d > radius) & new] == 0).all(), "nothing outside"
        assert up.any() and (d < radius).any(), f"{o.name} was painted"
        seen[o] = {tuple(np.round(x, 2)): a for x, a, u in zip(s.row_pos, alpha, up & new, strict=True) if u}
    both = seen[objs[0]].keys() & seen[objs[1]].keys()
    print(f"[paint] {len(both)} points on the border")
    assert both and all(abs(seen[objs[0]][k] - seen[objs[1]][k]) < 0.01 for k in both), "no seam"

    # white kept the light of the ground; a colour multiplies it, white takes it back
    def middle(o):
        s = painter._surface(o.name)
        mid = paint._distance(s.row_pos, *ends) < radius * 0.45
        mid &= s.paintable(normal, painter.ground)[s.row_face]
        return colors(o)[s.row[mid]], s.light[mid]

    lights = {o: middle(o)[1] for o in objs}
    assert any(x.min() < 0.9 for x in lights.values()), "the ground has shadows here"
    for color in ((1, 1, 1), (1.0, 0.2, 0.5), (1, 1, 1)):
        painter.begin(True, radius, 1.0, None, color)
        painter.dab(*ends, normal)
        assert painter.end()
        for o in objs:
            got, light = middle(o)
            assert np.allclose(light, lights[o]) and np.allclose(got[:, 3], 1)
            assert np.abs(got[:, :3] - light * np.array(color)).max() < 0.01, (o.name, color)

    # half strength, erased again: the stroke does not add up under one press
    painter.begin(False, radius, 0.5)
    for _ in range(3):
        painter.dab(*ends, normal)
    assert painter.end()
    for o in objs:
        s = painter._surface(o.name)
        mid = paint._distance(s.row_pos, *ends) < radius * 0.45
        mid &= s.paintable(normal, painter.ground)[s.row_face]
        assert (np.abs(colors(o)[s.row, 3][mid] - 0.5) < 0.02).all()

    # nothing here: no layers are made
    painter.begin(True, radius, 1.0)
    painter.dab([0, 0, 5000], [0, 0, 5000], normal)
    assert painter.missed and not painter.end()

    painter.finish()
    for o in objs:
        n, nv, slot, color, n_mats = before[o]
        me = o.data
        assert paint.NEW not in me.attributes and len(me.polygons) > n
        added = slots(o)[n:]
        fence = {i for i, m in enumerate(me.materials) if m.madagascar_rw.texture_name == "BAMBOO_FENCE_1"}
        assert not {i + 1 for i in fence} & set(added.tolist()), "the fence stays as it is"
        mats = [m.madagascar_rw for m in me.materials]
        assert {mats[i].texture_name for i in added} == {TEXTURE}
        alpha = colors(o)[get(me.loops, "vertex_index"), 3].reshape(-1, 3).max(1)
        assert (alpha[n:] > 0).all(), "empty layer faces are gone"
        old = [names[o][i] for i in slot]
        now = [mats[i].texture_name.lower() for i in slots(o)[:n]]
        assert now == [bpy.data.materials[x].madagascar_rw.texture_name.lower() for x in old]
        assert np.allclose(colors(o)[:nv], color, atol=1e-3), "the ground itself is unchanged"
        used = np.bincount(slots(o), minlength=len(mats))
        fresh = [i for i, m in enumerate(me.materials) if m.name not in names[o]]
        assert all(used[i] for i in fresh), "no empty slots"
        print(f"[paint] {o.name}: +{len(me.polygons) - n} faces, +{len(mats) - n_mats} materials")

    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    r = bpy.ops.export_scene.madagascar_bsp(filepath=str(out / "x.bsp"), use_selection=True)
    assert r == {"FINISHED"}
    for o, path in zip(objs, paths, strict=True):
        mesh, _ = check_file(out / path.name, load_bsp, world_to_mesh, material_fields)
        print(f"[paint] exported {mesh.num_triangles} of {len(o.data.polygons)}")
        assert mesh.num_triangles == len(o.data.polygons)

    # an object of the user's own, with colours per face corner
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=20, y_subdivisions=20, size=20, location=(0, 0, 900))
    grid = bpy.context.object
    grid.data.materials.append(bpy.data.materials.new("Plain"))
    grid.data.color_attributes.new("prelit", "BYTE_COLOR", "CORNER")
    grid.data.color_attributes["prelit"].data.foreach_set("color_srgb", np.ones(1600 * 4, np.float32))
    bpy.context.view_layer.update()
    painter = paint.Painter(bpy.context, TEXTURE)
    p, normal, texture = painter.hit((0.2, 0.2, 910), (0, 0, -1))
    painter.begin(True, 3.0, 1.0)
    painter.dab(p, p, normal)
    painter.dab(p, p + [4, 0, 0], normal)
    assert painter.end()
    painter.finish()
    ground = sys.modules[paint.__name__.replace(".paint", ".ground")]
    assert ground.is_merged(grid) and len(grid.data.polygons) == 400
    ground.split(grid.data)  # the checks below look at the copies
    alpha = colors(grid)[:, 3]
    assert (alpha[:1600] == 1).all() and alpha[1600:].max() == 1 and alpha[1600:].min() == 0
    assert 0 < len(grid.data.polygons) - 400 < 100

    # a coloured spot fades out in its colour, and not into the untinted texture
    painter = paint.Painter(bpy.context, "SNOW")
    p, normal, texture = painter.hit((-6.0, -6.0, 910), (0, 0, -1))
    painter.begin(True, 1.5, 1.0, texture, (1.0, 0.2, 0.1))
    painter.dab(p, p, normal)
    assert painter.end()
    s = painter._surface(grid.name)
    alpha = colors(grid)[s.row, 3].reshape(-1, 4)
    edge = (alpha.max(1) > 0) & (alpha.min(1) == 0)
    assert edge.sum() > 4
    got = colors(grid)[s.row, :3].reshape(-1, 4, 3)[edge]
    assert np.abs(got - (1.0, 0.2, 0.1)).max() < 0.01, "edge points have the colour"
    # next to another colour, they get a mix weighted by opacity
    painter.begin(True, 1.5, 1.0, texture, (0.1, 0.2, 1.0))
    painter.dab(p + [3, 0, 0], p + [3, 0, 0], normal)
    assert painter.end()
    alpha = colors(grid)[s.row, 3].reshape(-1, 4)
    edge = (alpha.max(1) > 0) & (alpha.min(1) == 0)
    assert np.abs(colors(grid)[s.row, 1].reshape(-1, 4)[edge] - 0.2).max() < 0.01
    painter.finish()

    # prepared layers that are still there, for example after an undo, are not exported
    painter = paint.Painter(bpy.context, "SNOW")
    count = [len(o.data.polygons) for o in objs]
    painter.prepare(spot, [0, 0, 1], "grass6", radius)
    assert all(len(o.data.polygons) > n for o, n in zip(objs, count, strict=True))
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    r = bpy.ops.export_scene.madagascar_bsp(filepath=str(out / "x.bsp"), use_selection=True)
    assert r == {"FINISHED"} and count == [len(o.data.polygons) for o in objs]
    print("[paint] ALL OK")
    return 0


if __name__ == "__main__":
    code = 1
    try:
        code = main()
    except Exception:  # noqa: BLE001
        import traceback

        traceback.print_exc()
    sys.stdout.flush()
    import os

    os._exit(code)
