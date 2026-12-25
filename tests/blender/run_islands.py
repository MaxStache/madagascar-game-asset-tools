"""Headless Blender: isolating a level island is display only.

    BLENDER_USER_RESOURCES=<scratch dir> blender -b --factory-startup \
        --python tests/blender/run_islands.py -- --zip <ext.zip> --level Levels/golf \
        --islands 11 --out <dir>

Isolates every island in Object and Edit Mode, checks that the visible faces
of all islands add up to the level, and that exports made while isolated are
byte-identical to exports made before. Exits non-zero on failure.
"""

import argparse
import sys
from pathlib import Path

import bpy


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", required=True)
    ap.add_argument("--level", required=True)
    ap.add_argument("--islands", type=int, required=True)
    ap.add_argument("--out", required=True)
    return ap.parse_args(argv)


def shown(objs) -> int:
    """Faces visible in Object Mode."""
    dg = bpy.context.evaluated_depsgraph_get()
    return sum(len(o.evaluated_get(dg).data.polygons) for o in objs)


def unhidden(objs) -> int:
    """Faces visible in Edit Mode."""
    return sum(sum(not p.hide for p in o.data.polygons) for o in objs)


def export(folder: Path, apply_modifiers: bool) -> dict:
    folder.mkdir(parents=True, exist_ok=True)
    res = bpy.ops.export_scene.madagascar_bsp(
        filepath=str(folder / "x.bsp"), use_selection=False, apply_modifiers=apply_modifiers
    )
    assert res == {"FINISHED"}, res
    return {p.name: p.read_bytes() for p in folder.glob("*.bsp")}


def main() -> int:
    args = parse_args()
    level, out = Path(args.level).resolve(), Path(args.out).resolve()
    bpy.ops.extensions.package_install_files(
        filepath=str(Path(args.zip).resolve()), repo="user_default", enable_on_install=True
    )
    files = [p.name for p in level.glob("*.bsp") if not p.stem.endswith("_NoShadow")]
    bpy.ops.import_scene.madagascar_bsp(
        directory=str(level) + "/", files=[{"name": n} for n in files], merge_layers=False
    )
    # collections of Col / Sky are hidden on import, which skips their evaluation
    for lc in bpy.context.view_layer.layer_collection.children[0].children:
        lc.hide_viewport = False
    state = bpy.context.scene.madagascar_islands
    objs = [
        o
        for o in bpy.data.objects
        if o.madagascar_bsp.is_bsp and o.madagascar_bsp.variant != "Sky"
    ]
    assert len(state.items) == args.islands, [(i.name, i.faces) for i in state.items]
    total = sum(len(o.data.polygons) for o in objs)
    assert sum(i.faces for i in state.items) == total

    before = export(out / "before", False)

    # an object transform must not confuse the display
    objs[0].location.x += 3.0
    objs[0].rotation_euler.z = 0.01
    bpy.ops.madagascar.scan_islands()
    print("[islands] after moving one object:", len(state.items))
    for i, item in enumerate(state.items):
        assert bpy.ops.madagascar.isolate_island(index=i) == {"FINISHED"}
        assert shown(objs) == item.faces, (item.name, shown(objs), item.faces)
        assert unhidden(objs) == item.faces, (item.name, unhidden(objs), item.faces)
    objs[0].location.x = 0.0
    objs[0].rotation_euler.z = 0.0

    state.items[1].name = "Hole"
    bpy.ops.madagascar.scan_islands()
    assert shown(objs) == unhidden(objs) == total, "rescan shows everything"
    assert "Hole" in [i.name for i in state.items], "rename survives a rescan"

    # switch islands in Edit Mode; select all must stay inside the island
    obj = max(objs, key=lambda o: len(o.data.polygons))
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.madagascar.isolate_island(index=0)
    assert obj.mode == "EDIT"
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.object.mode_set(mode="OBJECT")
    assert not any(p.select and p.hide for p in obj.data.polygons)
    assert sum(p.select for p in obj.data.polygons) == unhidden([obj]) < len(obj.data.polygons)

    # texture layers: together they are the whole island, base has no blended copy on top
    n_island = unhidden([obj])
    per_layer = []
    bpy.ops.object.mode_set(mode="EDIT")
    for layer in (1, 2, 3):
        bpy.ops.madagascar.show_layer(layer=layer)
        bpy.ops.object.mode_set(mode="OBJECT")
        per_layer.append(unhidden([obj]))
        faces = [p for p in obj.data.polygons if not p.hide]
        mats = {}
        for p in faces:
            key = tuple(sorted(tuple(obj.data.vertices[v].co) for v in p.vertices))
            mats.setdefault(key, set()).add(p.material_index)
        assert layer == 3 or all(len(m) == 1 for m in mats.values()), "one material per place"
        bpy.ops.object.mode_set(mode="EDIT")
    print("[islands] faces per layer", per_layer)
    assert sum(per_layer) == n_island and per_layer[1] > 0, (per_layer, n_island)

    # select one blended face, then its copies: the base below must be included
    for select_mode in ("FACE", "VERT"):
        bpy.ops.madagascar.show_layer(layer=2)
        bpy.ops.object.mode_set(mode="OBJECT")
        top = next(p.index for p in obj.data.polygons if not p.hide)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.madagascar.show_layer(layer=0)
        bpy.ops.mesh.select_mode(type=select_mode)
        bpy.ops.mesh.select_all(action="DESELECT")
        bpy.ops.object.mode_set(mode="OBJECT")
        me = obj.data
        me.polygons[top].select = True
        for v in me.polygons[top].vertices:
            me.vertices[v].select = True
        spots = {tuple(me.vertices[v].co) for v in me.polygons[top].vertices}
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.madagascar.select_stacked()
        bpy.ops.object.mode_set(mode="OBJECT")
        same = [p for p in me.polygons if {tuple(me.vertices[v].co) for v in p.vertices} == spots]
        assert len(same) > 1 and all(p.select for p in same), (select_mode, len(same))
        assert {tuple(v.co) for v in me.vertices if v.select} == spots, select_mode
        if select_mode == "VERT":
            assert all(v.select for v in me.vertices if tuple(v.co) in spots and not v.hide)
        bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.madagascar.show_layer(layer=2)
    bpy.ops.object.mode_set(mode="OBJECT")

    for apply in (False, True):
        after = export(out / f"isolated_{apply}", apply)
        assert before.keys() == after.keys()
        for name in before:
            assert before[name] == after[name], f"{name} differs (apply_modifiers={apply})"
    assert shown(objs) == state.items[0].faces, "still isolated after export"

    bpy.ops.madagascar.show_layer(layer=0)
    bpy.ops.madagascar.show_all_islands()
    assert shown(objs) == unhidden(objs) == total
    assert not any(o.modifiers for o in objs)
    print("[islands] ALL OK")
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
