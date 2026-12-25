"""Headless Blender: edited worlds export to valid BSPs.

    BLENDER_USER_RESOURCES=<scratch dir> blender -b --factory-startup \
        --python tests/blender/run_edit.py -- --zip <ext.zip> --level Levels/golf --out <dir>

Edits a render world (delete faces, subdivide, move the object, a new Blender
material with an image node, a quad) and the collision world (new surface id
on some faces), exports both, and checks the result is valid and contains the
edits. Exits non-zero on failure.
"""

import argparse
import sys
from pathlib import Path

import bmesh
import bpy


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", required=True)
    ap.add_argument("--level", required=True)
    ap.add_argument("--out", required=True)
    return ap.parse_args(argv)


def main() -> int:
    args = parse_args()
    level, out = Path(args.level).resolve(), Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.extensions.package_install_files(
        filepath=str(Path(args.zip).resolve()), repo="user_default", enable_on_install=True
    )
    opaque = next(level.glob("*_Opaque.bsp"))
    col = next(level.glob("*_Col.bsp"))
    bpy.ops.import_scene.madagascar_bsp(
        directory=str(level) + "/", files=[{"name": opaque.name}, {"name": col.name}],
        merge_layers=False,
    )
    r = bpy.data.objects[opaque.stem]
    c = bpy.data.objects[col.stem]
    n_r = len(r.data.polygons)

    # --- Game Preview: display settings only, and they come back
    scene, view = bpy.context.scene, bpy.context.scene.view_settings
    value = lambda: bpy.data.node_groups["Madagascar Shading"].nodes["Brightness"].outputs[0].default_value  # noqa: E731
    normal = (view.view_transform, view.look, 0.5, view.gamma)
    view.exposure = 0.5
    assert value() == 1.0
    old = next(m for m in bpy.data.materials if m.madagascar_rw.is_rw)
    old.node_tree.nodes.clear()  # like a material of an older add-on version
    scene.madagascar_game_preview = True
    assert (view.view_transform, view.exposure, value()) == ("Standard", 0.0, 2.0)
    assert any(n.type == "GROUP" for n in old.node_tree.nodes)
    scene.madagascar_game_preview = True  # twice must not forget the normal settings
    scene.madagascar_game_preview = False
    assert (view.view_transform, view.look, view.exposure, view.gamma) == normal, normal
    assert value() == 1.0
    scene.madagascar_game_preview = True  # stays on: the export below must not care

    # --- render world edits
    bm = bmesh.new()
    bm.from_mesh(r.data)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in range(200)], context="FACES")
    bm.faces.ensure_lookup_table()
    bmesh.ops.subdivide_edges(bm, edges=list(bm.faces[0].edges), cuts=1, use_grid_fill=True)
    # a new quad far away with a fresh (non-RW) material
    vs = [bm.verts.new(co) for co in ((0, 0, 50000), (100, 0, 50000), (100, 100, 50000), (0, 100, 50000))]
    quad = bm.faces.new(vs)
    new_mat = bpy.data.materials.new("Blender_Made")
    if new_mat.node_tree is None:  # 4.2; 5.x always has a node tree
        new_mat.use_nodes = True
    img = bpy.data.images.new("MyNewTexture", 4, 4)
    tex = new_mat.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = img
    r.data.materials.append(new_mat)
    quad.material_index = len(r.data.materials) - 1
    bm.to_mesh(r.data)
    bm.free()
    r.location = (1.0, 2.0, 3.0)  # export must undo this transform path
    r.data.calc_loop_triangles()
    expected = len(r.data.loop_triangles)

    # --- collision edits: surface 77 on the first 100 faces
    from bl_ext.user_default.madagascar_bsp import materials as mm  # type: ignore

    mat77 = mm.collision_material(77)
    c.data.materials.append(mat77)
    idx = len(c.data.materials) - 1
    for p in list(c.data.polygons)[:100]:
        p.material_index = idx

    res = bpy.ops.export_scene.madagascar_bsp(
        filepath=str(out / "x.bsp"), use_selection=False, use_source_names=True
    )
    assert res == {"FINISHED"}, res

    from madformats.bsp import load_bsp
    from madformats.worldbuild import world_to_mesh
    from madformats.worldbuild.validate import validate_world

    failures = []
    wr = load_bsp(out / opaque.name)
    wc = load_bsp(out / col.name)
    for name, w in ((opaque.name, wr), (col.name, wc)):
        problems = validate_world(w)
        if problems:
            failures.append(f"{name}: {problems[:3]}")
    mr, _ = world_to_mesh(wr)
    if not n_r - 200 + 2 < expected or mr.num_triangles != expected:
        failures.append(f"render triangles {mr.num_triangles} != {expected}")
    mats = wr.material_list.materials
    last = mats[-1]
    if last.texture is None or last.texture.diffuseTextureName.content != "MyNewTexture":
        failures.append("new material did not export its image name")
    # the moved object: positions shifted by location / scale in RW space
    shift = mr.positions[:, 1].max()  # RW y = Blender z
    if not 50000 + 300 - 1 < shift < 50000 + 300 + 1:
        failures.append(f"transform not applied: max RW y {shift}")
    mc, _ = world_to_mesh(wc)
    n77 = int((mc.tri_material == 77).sum())
    if n77 != 100:
        failures.append(f"surface 77 on {n77} triangles, expected 100")

    if failures:
        print("[edit] FAILED", *failures, sep="\n    ")
        return 1
    print("[edit] ALL OK")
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
