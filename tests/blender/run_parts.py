"""Headless Blender: separate objects are merged into one BSP on export.

    BLENDER_USER_RESOURCES=<scratch dir> blender -b --factory-startup \
        --python tests/blender/run_parts.py -- --zip <ext.zip> --level Levels/golf --out <dir>

Adds new objects (moved, mirrored, with a modifier, without a material) and a
separated piece to the Opaque BSP and a box to the Col BSP, exports, and checks
the geometry and materials of the result. Exits non-zero on failure.
"""

import argparse
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", required=True)
    ap.add_argument("--level", required=True)
    ap.add_argument("--out", required=True)
    return ap.parse_args(argv)


def select(*objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[-1]


def cube(name, location, scale=(1, 1, 1), material=None):
    bpy.ops.mesh.primitive_cube_add(size=2, location=location)
    o = bpy.context.object
    o.scale = scale  # on the object: the operator's scale is baked into the mesh
    o.name = name
    if material is not None:
        o.data.materials.append(material)
    return o


def targets(o) -> tuple:
    return o.madagascar_bsp.merge_render, o.madagascar_bsp.merge_col


def pasted(o) -> list:
    """Ctrl+C, Ctrl+V: the new objects."""
    select(o)
    before = set(bpy.data.objects)
    bpy.ops.view3d.copybuffer()
    bpy.ops.view3d.pastebuffer()
    return [n for n in bpy.data.objects if n not in before]


def triangles(mesh) -> set:
    return sorted(map(tuple, np.sort(mesh.positions[mesh.tris].reshape(-1, 9), axis=1).tolist()))


def volume(p) -> float:
    return float(np.einsum("ij,ij->i", p[:, 0], np.cross(p[:, 1], p[:, 2])).sum() / 6)


def main() -> int:
    args = parse_args()
    level, out = Path(args.level).resolve(), Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    # Blender's clipboard is a file there: keep it apart from other Blender instances
    bpy.context.preferences.filepaths.temporary_directory = str(out)
    bpy.ops.extensions.package_install_files(
        filepath=str(Path(args.zip).resolve()), repo="user_default", enable_on_install=True
    )
    from madformats.bsp import load_bsp
    from madformats.worldbuild import world_to_mesh
    from madformats.worldbuild.validate import validate_world

    opaque, col = next(level.glob("*_Opaque.bsp")), next(level.glob("*_Col.bsp"))
    bpy.ops.import_scene.madagascar_bsp(
        directory=str(level) + "/", files=[{"name": opaque.name}, {"name": col.name}]
    )
    for lc in bpy.context.view_layer.layer_collection.children[-1].children:
        lc.hide_viewport = False
    bsp, colbsp = bpy.data.objects[opaque.stem], bpy.data.objects[col.stem]
    n_mats = len(bsp.material_slots)
    shared = bsp.material_slots[2].material  # used by one slot only

    new_mat = bpy.data.materials.new("New")
    new_mat.use_nodes = True
    tex = new_mat.node_tree.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.new("MyNewTexture", 4, 4)
    z = 500.0  # far above everything, to find the cubes again
    plain = cube("plain", (0, 0, z), material=new_mat)
    mirrored = cube("mirrored", (10, 0, z), (-1, 2, 1), shared)
    array = cube("array", (20, 0, z))
    array.modifiers.new("Array", "ARRAY").count = 3
    solid = cube("solid", (0, 0, z))
    from bl_ext.user_default.madagascar_bsp import materials as mm  # type: ignore

    solid.data.materials.append(mm.collision_material(77))

    def export(folder, selected=False):
        (out / folder).mkdir(exist_ok=True)
        try:
            return bpy.ops.export_scene.madagascar_bsp(
                filepath=str(out / folder / "x.bsp"), use_selection=selected
            )
        except RuntimeError as exc:  # an ERROR report
            return str(exc)

    # separate some faces of the BSP (keeps its BSP properties)
    select(bsp)
    for p in bsp.data.polygons:
        p.select = p.index < 500
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.separate(type="SELECTED")
    bpy.ops.object.mode_set(mode="OBJECT")
    piece = next(o for o in bpy.context.selected_objects if o != bsp)
    assert "Merge on Export" in str(export("clash")), "same file name must be refused"

    # "Not a BSP Anymore": the piece only, although the BSP is active and selected too
    everything = world_to_mesh(load_bsp(opaque))[0].num_triangles
    select(piece, bsp)
    assert bpy.ops.madagascar.unmark_bsp() == {"FINISHED"}
    assert bsp.madagascar_bsp.is_bsp and not piece.madagascar_bsp.is_bsp
    assert export("unmarked") == {"FINISHED"}
    count = world_to_mesh(load_bsp(out / "unmarked" / opaque.name))[0].num_triangles
    assert count < everything, "the piece is not exported by itself"
    select(piece, bsp)
    assert bpy.ops.madagascar.add_parts() == {"FINISHED"}
    assert export("unmarked") == {"FINISHED"}
    count = world_to_mesh(load_bsp(out / "unmarked" / opaque.name))[0].num_triangles
    assert count == everything, (count, everything)
    select(piece)
    assert bpy.ops.madagascar.remove_parts() == {"FINISHED"}
    piece.madagascar_bsp.is_bsp = True
    select(piece)  # alone
    assert bpy.ops.madagascar.unmark_bsp() == {"FINISHED"}
    assert not piece.madagascar_bsp.is_bsp
    piece.madagascar_bsp.is_bsp = True  # merging has to work without the button too

    select(plain, mirrored, array, piece, bsp)
    assert bpy.ops.madagascar.add_parts() == {"FINISHED"}
    select(solid, colbsp)
    assert bpy.ops.madagascar.add_parts() == {"FINISHED"}
    objects_before = {o.name: len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH"}

    # only a part selected, in island view and Edit Mode: the whole BSP is exported
    bpy.ops.madagascar.isolate_island(index=0)
    select(array)
    bpy.ops.object.mode_set(mode="EDIT")
    assert export("part", selected=True) == {"FINISHED"}
    bpy.ops.object.mode_set(mode="OBJECT")
    assert [p.name for p in (out / "part").glob("*.bsp")] == [opaque.name]
    bpy.ops.madagascar.show_all_islands()
    assert export("all") == {"FINISHED"}
    assert (out / "part" / opaque.name).read_bytes() == (out / "all" / opaque.name).read_bytes()
    assert objects_before == {
        o.name: len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH"
    }, "export must not change the scene"

    world = load_bsp(out / "all" / opaque.name)
    assert not validate_world(world)
    mesh, _ = world_to_mesh(world)
    old, _ = world_to_mesh(load_bsp(opaque))
    height = mesh.positions[mesh.tris][:, :, 1].min(1)  # RW Y is up
    new = height > (z - 50) * 100
    assert new.sum() == 12 * 5, f"{new.sum()} new triangles"
    rest = mesh.positions[mesh.tris[~new]]
    kept = sorted(map(tuple, np.sort(rest.reshape(-1, 9), axis=1).tolist()))
    assert kept == triangles(old), "separated piece + rest = original"

    mats = world.material_list.materials
    assert len(mats) == n_mats + 2, f"{len(mats)} materials"  # New + one for no material
    pos, mat = mesh.positions[mesh.tris[new]], mesh.tri_material[new]
    names = {m: mats[m].texture and mats[m].texture.diffuseTextureName.content for m in set(mat.tolist())}
    assert "MyNewTexture" in names.values() and 2 in names, names
    x = pos[:, :, 0].mean(1)
    for name, lo, hi, vol in (("plain", -200, 200, 8), ("mirrored", 800, 1200, 16), ("array", 1800, 2700, 24)):
        part = pos[(x > lo) & (x < hi)].astype(np.float64)
        part -= part.reshape(-1, 3).mean(0)
        got = volume(part) / 1e6
        assert abs(got - vol) < 0.01, f"{name}: volume {got}, expected {vol} (negative = inside out)"

    cmesh, _ = world_to_mesh(load_bsp(out / "all" / col.name))
    cold, _ = world_to_mesh(load_bsp(col))
    added = (cmesh.tri_material == 77).sum() - (cold.tri_material == 77).sum()
    assert added == 12 and cmesh.num_triangles == cold.num_triangles + 12, added

    # one cube in both BSPs, added in one go with a collision BSP selected too
    both = cube("both", (40, 0, z), material=shared)
    select(both, colbsp, bsp)
    assert bpy.ops.madagascar.add_parts() == {"FINISHED"}
    assert targets(both) == (bsp.name, colbsp.name)
    assert targets(bsp) == targets(colbsp) == ("", "")
    both.madagascar_bsp.part_surface = 1234
    select(both)
    assert export("both", selected=True) == {"FINISHED"}
    assert {p.name for p in (out / "both").glob("*.bsp")} == {opaque.name, col.name}
    boxes = []
    for name in (opaque.name, col.name):
        w = load_bsp(out / "both" / name)
        assert not validate_world(w, name == col.name)
        m, _ = world_to_mesh(w)
        at = m.positions[m.tris]
        hit = (at[:, :, 1].min(1) > (z - 50) * 100) & (np.abs(at[:, :, 0].mean(1) - 4000) < 200)
        assert hit.sum() == 12, (name, hit.sum())
        boxes.append(sorted(map(tuple, np.sort(at[hit].reshape(-1, 9), axis=1).tolist())))
        if name == col.name:
            assert set(m.tri_material[hit].tolist()) == {1234}
            assert (m.tri_material == 77).sum() - (cold.tri_material == 77).sum() == 12
    assert boxes[0] == boxes[1], "same shape in both"
    # copies: only the object itself, merged into the same BSPs
    new = pasted(both)
    assert len(new) == 1, [o.name for o in new]
    select(both)
    bpy.ops.object.duplicate()
    new.append(bpy.context.object)
    for o in new:
        assert targets(o) == (bsp.name, colbsp.name), targets(o)
    # a copy of the BSP and a new name do not change where the parts go
    twin = bsp.copy()
    bpy.context.collection.objects.link(twin)
    assert targets(both) == (bsp.name, colbsp.name)
    bpy.data.objects.remove(twin)
    old_name, bsp.name = bsp.name, "renamed"
    assert targets(both) == ("renamed", colbsp.name)
    bsp.name = old_name
    # only a fitting BSP can be chosen
    for wrong in (colbsp.name, both.name, "no such object"):
        both.madagascar_bsp.merge_render = wrong
        assert targets(both) == (bsp.name, colbsp.name), wrong
    # files saved with object pointers are converted on load
    legacy = new.pop()
    lp = legacy.madagascar_bsp
    lp.merge_render = lp.merge_col = ""
    lp.part_of, lp.part_of_col = bsp, colbsp
    assert targets(legacy) == (bsp.name, colbsp.name)
    handler = [h for h in bpy.app.handlers.load_post if h.__name__ == "convert_old_targets"]
    handler[0]()
    assert (lp.part_of, lp.part_of_col) == (None, None)
    assert targets(legacy) == (bsp.name, colbsp.name) and len(copies := pasted(legacy)) == 1
    for o in (*new, *copies, legacy):
        bpy.data.objects.remove(o)
    select(both)
    # collision only: gone from the render BSP
    both.madagascar_bsp.merge_render = ""
    assert export("colonly", selected=True) == {"FINISHED"}
    assert [p.name for p in (out / "colonly").glob("*.bsp")] == [col.name]
    assert bpy.ops.madagascar.remove_parts() == {"FINISHED"}
    assert targets(both) == ("", "")

    # editing the active object's settings edits all selected parts, but no BSP
    a, b, c = (cube(n, (60, 0, z)) for n in ("multi_a", "multi_b", "multi_c"))
    select(b, bsp, colbsp, a)
    pa, pb, pc = (o.madagascar_bsp for o in (a, b, c))
    pa.merge_render, pa.merge_col, pa.part_surface = bsp.name, colbsp.name, 55
    assert (*targets(b), pb.part_surface) == (bsp.name, colbsp.name, 55)
    assert (*targets(c), pc.part_surface) == ("", "", 0), "not selected"
    for o in (bsp, colbsp):
        assert (*targets(o), o.madagascar_bsp.part_surface) == ("", "", 0), o.name
    pb.part_surface = 7
    assert pa.part_surface == 55, "only edits of the active object spread"
    # flags are bits of that number, and only the edited one spreads
    pa.part_surface, pb.part_surface = 0x40, 0x20  # the first one spreads, then b differs
    pa.col_no_camera = True
    assert (pa.part_surface, pb.part_surface) == (0x50, 0x30), "other bits stay"
    assert pb.col_ledge and pb.col_no_camera and not (pb.col_face_trigger or pb.col_no_actors)
    pa.col_no_camera = False
    assert (pa.part_surface, pb.part_surface) == (0x40, 0x20)
    pa.merge_render = pa.merge_col = ""
    assert targets(b) == ("", "")
    for o in (a, b, c):
        bpy.data.objects.remove(o)

    # assigning flags to faces, by checkbox and by number
    select(solid)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    for kwargs, want in (({"surface": 5}, 5), ({"surface": 0, "col_ledge": True, "col_no_camera": True}, 0x30)):
        assert bpy.ops.madagascar.col_surface(**kwargs) == {"FINISHED"}
        mp = solid.active_material.madagascar_rw
        assert mp.col_surface == want, (mp.col_surface, want)
    assert mp.col_ledge and mp.col_no_camera and not (mp.col_face_trigger or mp.col_no_actors)
    bpy.ops.object.mode_set(mode="OBJECT")

    # vertex colours: whole objects, then selected vertices with opacity only
    def colors(o):
        a = o.data.color_attributes["prelit"]
        v = np.empty(len(a.data) * 4, np.float32)
        a.data.foreach_get("color_srgb", v)
        return np.round(v.reshape(-1, 4) * 255).astype(int)

    vc = bpy.context.scene.madagascar_vertex_color
    vc.color = (200 / 255, 100 / 255, 50 / 255)
    alpha = colors(piece)[:, 3].copy()
    untouched = colors(bsp).copy()
    select(plain, piece)
    assert bpy.ops.madagascar.set_vertex_color() == {"FINISHED"}
    assert (colors(plain) == (200, 100, 50, 255)).all(), "created, opaque"
    assert (colors(piece)[:, :3] == (200, 100, 50)).all() and (colors(piece)[:, 3] == alpha).all()
    assert (colors(bsp) == untouched).all(), "unselected object"
    select(plain)
    for v in plain.data.vertices:
        v.select = v.index == 0
    for e in (*plain.data.edges, *plain.data.polygons):
        e.select = False
    bpy.ops.object.mode_set(mode="EDIT")
    vc.use_color, vc.use_alpha, vc.alpha = False, True, 0.0
    assert bpy.ops.madagascar.set_vertex_color() == {"FINISHED"} and plain.mode == "EDIT"
    bpy.ops.object.mode_set(mode="OBJECT")
    assert colors(plain).tolist() == [[200, 100, 50, 0]] + [[200, 100, 50, 255]] * 7
    assert export("colored") == {"FINISHED"}
    cm, _ = world_to_mesh(load_bsp(out / "colored" / opaque.name))
    top = cm.positions[:, 1] > (z - 50) * 100
    got = {tuple(c) for c in cm.colors[top & (np.abs(cm.positions[:, 0]) < 200)].tolist()}
    assert got == {(200, 100, 50, 0), (200, 100, 50, 255)}, got

    # collision flags of single faces, on an object that is drawn and solid
    bpy.ops.madagascar.show_all_islands()
    select(plain)
    pp = plain.madagascar_bsp
    pp.merge_col, pp.part_surface = colbsp.name, 0x40
    slots = [f.material_index for f in plain.data.polygons]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT")
    bm = bmesh.from_edit_mesh(plain.data)
    bm.faces.ensure_lookup_table()
    for i in (1, 3):
        bm.faces[i].select_set(True)
    bmesh.update_edit_mesh(plain.data)
    assert not pp.face_ledge
    pp.face_ledge = True
    pp.face_no_camera = True
    assert pp.face_ledge and pp.face_no_camera and not pp.face_face_trigger
    pp.face_no_camera = False
    bpy.ops.mesh.select_all(action="DESELECT")
    assert not pp.face_ledge
    assert bpy.ops.madagascar.face_flags(action="SELECT") == {"FINISHED"}
    bpy.ops.object.mode_set(mode="OBJECT")
    assert [f.index for f in plain.data.polygons if f.select] == [1, 3]
    assert [f.material_index for f in plain.data.polygons] == slots, "looks the same"

    def flags_in_file(folder):
        old = np.bincount(world_to_mesh(load_bsp(col))[0].tri_material, minlength=256)
        assert export(folder) == {"FINISHED"}
        new = np.bincount(
            world_to_mesh(load_bsp(out / folder / col.name))[0].tri_material, minlength=256
        )
        gain = new - old
        return {i: int(gain[i]) for i in (0x40, 0x60, 0x70)}

    before = len(plain.data.polygons)
    assert before == 6
    assert flags_in_file("faces") == {0x40: 8, 0x60: 4, 0x70: 0}
    plain.modifiers.new("Array", "ARRAY").count = 2
    assert flags_in_file("faces2") == {0x40: 16, 0x60: 8, 0x70: 0}, "through modifiers"
    plain.modifiers.clear()
    bpy.ops.object.mode_set(mode="EDIT")
    assert bpy.ops.madagascar.face_flags(action="RESET") == {"FINISHED"}
    assert flags_in_file("faces3") == {0x40: 12, 0x60: 0, 0x70: 0}, "from Edit Mode"
    bpy.ops.object.mode_set(mode="OBJECT")

    select(plain)
    assert bpy.ops.madagascar.remove_parts() == {"FINISHED"}
    assert targets(plain) == ("", "")
    print("[parts] ALL OK")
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
