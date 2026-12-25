"""Headless Blender: painting that adds the geometry it needs.

    BLENDER_USER_RESOURCES=<scratch dir> blender -b --factory-startup \
        --python tests/blender/run_detail.py -- --zip <ext.zip> --level Levels/golf --out <dir>

Exits non-zero on failure.
"""

import argparse
import sys
import time
from pathlib import Path

import bpy
import numpy as np


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", required=True)
    ap.add_argument("--level", required=True)
    ap.add_argument("--out", required=True)
    return ap.parse_args(argv)


def get(items, name, n=1, dtype=np.int32):
    out = np.empty(len(items) * n, dtype)
    items.foreach_get(name, out)
    return out.reshape(-1, n) if n > 1 else out


def area(me):
    return get(me.polygons, "area", 1, np.float32).sum(dtype=np.float64)


def open_edges(me):
    """Length of all edges with one face, by position: grows if a gap opens."""
    co = np.unique(np.round(get(me.vertices, "co", 3, np.float32), 3), axis=0, return_inverse=True)
    place = co[1].reshape(-1)
    pairs, corner = [], place[get(me.loops, "vertex_index")]
    for p in me.polygons:
        c = corner[p.loop_start : p.loop_start + p.loop_total]
        pairs.append(np.column_stack([c, np.roll(c, -1)]))
    pairs = np.sort(np.concatenate(pairs), axis=1)
    keys, count = np.unique(pairs, axis=0, return_counts=True)
    keys = keys[count == 1]
    return np.linalg.norm(co[0][keys[:, 0]] - co[0][keys[:, 1]], axis=1).sum()


def main() -> int:
    args = parse_args()
    level, out = Path(args.level).resolve(), Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.extensions.package_install_files(
        filepath=str(Path(args.zip).resolve()), repo="user_default", enable_on_install=True
    )
    from madformats.bsp import load_bsp
    from madformats.worldbuild import world_to_mesh

    addon = next(n for n in sys.modules if n.endswith("madagascar_bsp"))
    ground, paint = sys.modules[addon + ".ground"], sys.modules[addon + ".paint"]

    # 1. two huge triangles, a small brush in the middle: nothing could be painted before
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=False)
    results = {}
    for quality in ("LOW", "MEDIUM", "HIGH"):
        bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 900))
        plane = bpy.context.object
        me = plane.data
        me.materials.append(bpy.data.materials.new("Plain"))
        size = area(me)
        painter = paint.Painter(bpy.context, "SNOW")
        p, normal, texture = painter.hit((3.1, 4.2, 910), (0, 0, -1))
        painter.begin(True, 2.0, 1.0, texture)
        painter.dab(p, p, normal)
        assert painter.missed
        painter.dab(p, p + [5, 0, 0], normal)
        added = painter.refine(quality)
        assert not painter.missed and painter.end()
        painter.finish()
        assert ground.is_merged(plane), "layers are merged again"
        faces = len(me.polygons)
        mask = get(me.attributes[ground.MASK].data, "value")
        layer = int((mask > 0).sum())
        assert added == faces + layer - 2, (added, faces, layer)
        assert abs(area(me) - size) < 1e-2 and abs(open_edges(me) - 160) < 0.01, "gap or overlap"
        assert (get(me.polygons, "loop_total") == 3).all()
        assert (get(me.polygons, "normal", 3, np.float32)[:, 2] > 0.99).all()
        # UVs are still the flat projection
        co = get(me.vertices, "co", 3, np.float32)[get(me.loops, "vertex_index")]
        uv = get(me.uv_layers["UVMap"].data, "uv", 2, np.float32)
        assert np.abs(uv - (co[:, :2] / 40 + 0.5)).max() < 1e-4
        # opacity against the real brush, at the middle of every triangle
        a = get(me.color_attributes["Layer 2 Color"].data, "color_srgb", 4, np.float32)[:, 3]
        middle = co.reshape(-1, 3, 3).mean(1) + np.array(plane.location)
        want = paint._falloff(paint._distance(middle, p, p + [5, 0, 0]) / 2.0)
        error = np.abs(a.reshape(-1, 3).mean(1) - want).max()
        # no slivers
        tri = co.reshape(-1, 3, 3)
        side = np.linalg.norm(tri - np.roll(tri, -1, axis=1), axis=2)
        shape = 4 * np.sqrt(3) * get(me.polygons, "area", 1, np.float32) / (side**2).sum(1)
        results[quality] = (added, round(float(error), 3), round(float(shape.min()), 2))
        assert shape.min() > 0.3, shape.min()
        bpy.data.objects.remove(plane)
    print("quality: triangles added, worst opacity error, worst shape", results)
    assert results["LOW"][0] < results["MEDIUM"][0] < results["HIGH"][0] < 3000
    assert results["HIGH"][1] < 0.15 and results["MEDIUM"][1] < 0.3

    # 2. a real level, across objects: layers stay exact copies, no gaps, export works
    paths = [next(level.glob(f"*_{v}.bsp")) for v in ("Opaque", "NoShadow")]
    bpy.ops.import_scene.madagascar_bsp(
        directory=str(level) + "/", files=[{"name": q.name} for q in paths]
    )
    for lc in bpy.context.view_layer.layer_collection.children[-1].children:
        lc.hide_viewport = False
    objs = [bpy.data.objects[q.stem] for q in paths]
    before = [(len(o.data.polygons), area(o.data), open_edges(o.data)) for o in objs]
    masks = [int((get(o.data.attributes[ground.MASK].data, "value") > 0).sum()) for o in objs]
    painter = paint.Painter(bpy.context, "SNOW")
    rng, spots = np.random.default_rng(1), []
    lo = np.min([q[1] for q in painter.objects], axis=0)
    hi = np.max([q[2] for q in painter.objects], axis=0)
    while len(spots) < 4:
        x, y = rng.uniform(lo[:2], hi[:2])
        hit = painter.hit((x, y, hi[2] + 5), (0, 0, -1))
        if hit and hit[1][2] > 0.8 and hit[2] in painter.ground:
            spots.append(hit)
    for show in (True, False):
        for p, normal, texture in spots:
            painter.begin(show, 1.5 if show else 0.7, 1.0, texture)
            painter.dab(p, p + [2, 1, 0], normal)
            t = time.perf_counter()
            n = painter.refine("MEDIUM")
            print(f"{'paint' if show else 'erase'}: {n:+} triangles, {time.perf_counter() - t:.2f} s")
            assert painter.end() and abs(n) < 5000
    painter.finish()
    for o, (faces, size, edges), layered in zip(objs, before, masks, strict=True):
        me = o.data
        assert ground.is_merged(o)
        left = [m for m in me.materials if m.madagascar_rw.tfb_unknown_2d8]
        slot = np.array([m in left for m in me.materials])[get(me.polygons, "material_index")]
        print(o.name, faces, "->", len(me.polygons), "faces; open edges", edges, "->", open_edges(me),
              "; unmerged", int(slot.sum()))
        assert abs(area(me) / size - 1) < 1e-5
        assert abs(open_edges(me) - edges) < edges * 1e-3 + 1, "gap"
        assert int((get(me.attributes[ground.MASK].data, "value") > 0).sum()) > layered or (
            len(me.polygons) == faces
        )
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    r = bpy.ops.export_scene.madagascar_bsp(filepath=str(out / "x.bsp"), use_selection=True)
    assert r == {"FINISHED"}
    for q, o in zip(paths, objs, strict=True):
        mesh = world_to_mesh(load_bsp(out / q.name))[0]
        assert mesh.num_triangles >= len(o.data.polygons)
    print("DETAIL PASS")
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
