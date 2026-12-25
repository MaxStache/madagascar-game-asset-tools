"""Headless Blender: adding, fading and removing texture layers.

    BLENDER_USER_RESOURCES=<scratch dir> blender -b --factory-startup \
        --python tests/blender/run_layers.py -- --zip <ext.zip> --level Levels/golf --out <dir>

Exits non-zero on failure.
"""

import argparse
import sys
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
    return out


def slots(obj):
    return get(obj.data.polygons, "material_index")


def alphas(obj, slot):
    """Vertex alphas (bytes) of the faces of one slot."""
    a = obj.data.color_attributes["prelit"]
    v = get(a.data, "color_srgb", 4, np.float32).reshape(-1, 4)[:, 3]
    if a.domain == "POINT":
        v = v[get(obj.data.loops, "vertex_index")]
    return np.round(v[np.repeat(slots(obj) == slot, get(obj.data.polygons, "loop_total"))] * 255)


def levels(obj):
    return [s.material.madagascar_rw.tfb_unknown_2d8 for s in obj.material_slots]


def pick(obj, faces):
    """Select faces in Edit Mode."""
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.object.mode_set(mode="OBJECT")
    obj.data.polygons.foreach_set("select", faces)
    bpy.ops.object.mode_set(mode="EDIT")


def check_file(path, load_bsp, world_to_mesh, material_fields):
    """The rules all shipped levels follow."""
    world = load_bsp(path)
    level = [material_fields(m).tfb_unknown_2d8 for m in world.material_list.materials]
    for i, n in enumerate(level):
        assert n == 0 or level[i - 1] == n - 1, f"slot {i}: layer {n} after {level[i - 1]}"

    def walk(s):
        if hasattr(s, "left_child"):
            walk(s.left_child)
            walk(s.right_child)
            return
        for c in s.extension.children:
            if type(c).__name__ == "RW_BinMeshPlugin":
                order = [m.materialIndex for m in c.meshes]
                for m in order:
                    if level[m] and m - 1 in order:
                        assert order.index(m - 1) < order.index(m), "layer drawn before its base"

    walk(world.root_sector)
    return world_to_mesh(world)[0], level


def main() -> int:
    args = parse_args()
    level, out = Path(args.level).resolve(), Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.extensions.package_install_files(
        filepath=str(Path(args.zip).resolve()), repo="user_default", enable_on_install=True
    )
    ground = next(m for n, m in sys.modules.items() if n.endswith("madagascar_bsp.ground"))
    from madformats.bsp import load_bsp
    from madformats.worldbuild import world_to_mesh
    from madformats.worldbuild.materials import material_fields

    opaque, col = next(level.glob("*_Opaque.bsp")), next(level.glob("*_Col.bsp"))
    bpy.ops.import_scene.madagascar_bsp(
        directory=str(level) + "/", files=[{"name": opaque.name}, {"name": col.name}],
        merge_layers=False,
    )
    for lc in bpy.context.view_layer.layer_collection.children[-1].children:
        lc.hide_viewport = False
    bsp, colbsp = bpy.data.objects[opaque.stem], bpy.data.objects[col.stem]
    ops = bpy.ops.madagascar
    before, n0, lv0 = slots(bsp), len(bsp.data.polygons), levels(bsp)
    names0 = [s.material.name for s in bsp.material_slots]

    def export(name):
        if bpy.context.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        bpy.ops.object.select_all(action="DESELECT")
        bsp.select_set(True)
        colbsp.select_set(True)
        r = bpy.ops.export_scene.madagascar_bsp(filepath=str(out / name / "x.bsp"), use_selection=True)
        assert r == {"FINISHED"}
        return check_file(out / name / opaque.name, load_bsp, world_to_mesh, material_fields)

    # 1. a material without layers, on some of its faces, from Edit Mode
    plain = next(
        i for i, n in enumerate(lv0)
        if n == 0 and (i + 1 == len(lv0) or lv0[i + 1] == 0) and (before == i).sum() > 20
    )
    faces = np.zeros(n0, bool)
    faces[np.nonzero(before == plain)[0][:10]] = True
    pick(bsp, faces)
    assert ops.add_layer(texture="grass6", opacity=0.5) == {"FINISHED"}
    assert bpy.context.mode == "EDIT_MESH"
    bpy.ops.object.mode_set(mode="OBJECT")
    new = bsp.active_material_index
    assert new == plain + 1 and levels(bsp) == lv0[: plain + 1] + [1] + lv0[plain + 1 :]
    now = slots(bsp)
    assert (now == new).sum() == 10 and len(now) == n0 + 10
    assert (now[:n0] == before + (before > plain)).all(), "all other faces keep their material"
    assert set(alphas(bsp, new)) == {128}, "50 %"
    assert (get(bsp.data.polygons, "select", 1, bool) == (now == new)).all(), "new faces selected"
    m = bsp.material_slots[new].material.madagascar_rw
    assert (m.tfb_blend_mode, m.tfb_alpha_func, m.tfb_alpha_ref) == (3, 5, 2)
    mesh, lv = export("one")
    assert mesh.num_triangles == n0 + 10 and lv == levels(bsp)
    assert set(mesh.colors[mesh.tris[mesh.tri_material == new]][..., 3].ravel()) == {128}

    # 2. more faces, same texture: the layer is extended, no new material
    faces = np.zeros(len(now), bool)
    faces[np.nonzero(now == plain)[0][10:15]] = True
    pick(bsp, faces)
    n_slots = len(bsp.material_slots)
    assert ops.add_layer(texture="GRASS6", opacity=1.0) == {"FINISHED"}
    bpy.ops.object.mode_set(mode="OBJECT")
    assert len(bsp.material_slots) == n_slots and (slots(bsp) == new).sum() == 15

    # 3. another texture on other faces: they get their own layered material
    now = slots(bsp)
    faces = np.zeros(len(now), bool)
    faces[np.nonzero(now == plain)[0][15:20]] = True
    pick(bsp, faces)
    assert ops.add_layer(texture="SNOW", opacity=1.0) == {"FINISHED"}
    bpy.ops.object.mode_set(mode="OBJECT")
    now = slots(bsp)
    assert len(bsp.material_slots) == n_slots + 2 and levels(bsp)[-2:] == [0, 1]
    assert (now == n_slots).sum() == (now == n_slots + 1).sum() == 5
    # third layer, picking the faces by their second one
    pick(bsp, now == n_slots + 1)
    assert ops.add_layer(texture="grass6", opacity=0.25) == {"FINISHED"}
    bpy.ops.object.mode_set(mode="OBJECT")
    assert levels(bsp)[-3:] == [0, 1, 2] and (slots(bsp) == n_slots + 2).sum() == 5
    export("three")

    # 4. opacity of one layer only
    bpy.ops.object.mode_set(mode="OBJECT")
    bsp.active_material_index = n_slots + 1
    assert ops.fill_layer(opacity=0.0) == {"FINISHED"}
    assert set(alphas(bsp, n_slots + 1)) == {0} and set(alphas(bsp, n_slots + 2)) == {64}
    # an imported layer that shares vertices with the others
    shared = next(
        i for i, n in enumerate(levels(bsp))
        if n == 1 and np.isin(*(get(bsp.data.loops, "vertex_index")[np.repeat(sel, 3)]
                                for sel in (slots(bsp) == i, slots(bsp) != i))).any()
    )
    others = [i for i in range(len(bsp.material_slots)) if i != shared and (slots(bsp) == i).any()]
    old_alpha, old_slots = {i: alphas(bsp, i) for i in others}, slots(bsp)
    bsp.active_material_index = shared
    assert ops.fill_layer(opacity=0.2) == {"FINISHED"}
    assert (slots(bsp) == old_slots).all(), "draw order kept"
    assert set(alphas(bsp, shared)) == {51}
    assert all((alphas(bsp, i) == a).all() for i, a in old_alpha.items()), "others untouched"
    export("faded")

    # 6. removing the middle layer moves the upper one down
    count = len(bsp.data.polygons)
    assert ops.remove_layer(slot=n_slots + 1) == {"FINISHED"}
    assert levels(bsp)[-2:] == [0, 1] and len(bsp.data.polygons) == count - 5
    assert bsp.material_slots[-1].material.madagascar_rw.texture_name == "grass6"
    assert set(alphas(bsp, n_slots + 1)) == {64}
    # from some faces only: the others keep the layer
    now = slots(bsp)
    faces = np.zeros(len(now), bool)
    faces[np.nonzero(now == new)[0][:5]] = True
    pick(bsp, faces)
    assert ops.remove_layer(slot=new) == {"FINISHED"}
    bpy.ops.object.mode_set(mode="OBJECT")
    assert (slots(bsp) == new).sum() == 10, (slots(bsp) == new).sum()
    export("removed")

    # 7. an object merged into render and collision: solid only once
    base_col = world_to_mesh(load_bsp(out / "removed" / col.name))[0].num_triangles
    base_ren = world_to_mesh(load_bsp(out / "removed" / opaque.name))[0].num_triangles
    bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 0, 50))
    cube = bpy.context.object
    try:
        assert ops.add_layer(texture="SNOW") == {"CANCELLED"}
    except RuntimeError as exc:
        assert "needs a material" in str(exc), exc
    cube.data.materials.append(bpy.data.materials.new("Plain"))
    assert ops.add_layer(texture="SNOW", opacity=0.5) == {"FINISHED"}
    assert len(cube.data.polygons) == 6, "a first layer is stored on the same faces"
    ground.split(cube.data)  # the checks below look at the copies
    assert len(cube.data.polygons) == 12 and set(alphas(cube, 1)) == {128}
    assert set(alphas(cube, 0)) == {255}
    cube.madagascar_bsp.merge_render, cube.madagascar_bsp.merge_col = bsp.name, colbsp.name
    mesh, _ = export("cube")
    assert mesh.num_triangles == base_ren + 24
    assert world_to_mesh(load_bsp(out / "cube" / col.name))[0].num_triangles == base_col + 12

    # 8. more layers than the original levels have, up to our own limit
    bpy.ops.object.select_all(action="DESELECT")
    cube.select_set(True)
    bpy.context.view_layer.objects.active = cube
    for n in range(2, 8):
        cube.active_material_index = 0
        assert ops.add_layer(texture="SNOW" if n % 2 else "grass6", opacity=0.5) == {"FINISHED"}
        assert levels(cube) == list(range(n + 1)) and len(cube.data.polygons) == 6 * (n + 1)
    assert ops.show_layer(layer=5) == {"FINISHED"} and ops.show_layer(layer=0) == {"FINISHED"}
    try:
        assert ops.add_layer(texture="SNOW") == {"CANCELLED"}
    except RuntimeError as exc:
        assert "8 layers" in str(exc), exc
    mesh, lv = export("deep")
    assert mesh.num_triangles == base_ren + 12 * 8 and max(lv) == 7
    assert world_to_mesh(load_bsp(out / "deep" / col.name))[0].num_triangles == base_col + 12

    # the rest of the level is as it was
    assert [s.material.name for s in bsp.material_slots][: plain + 1] == names0[: plain + 1]
    print("[layers] ALL OK")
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
