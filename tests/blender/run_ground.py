"""Headless Blender: ground whose texture layers are merged into one mesh.

    BLENDER_USER_RESOURCES=<scratch dir> blender -b --factory-startup \
        --python tests/blender/run_ground.py -- --zip <ext.zip> --level Levels/golf --out <dir>

Exits non-zero on failure.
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


def get(items, name, n=1, dtype=np.int32):
    out = np.empty(len(items) * n, dtype)
    items.foreach_get(name, out)
    return out.reshape(-1, n) if n > 1 else out


def mode(m):
    if bpy.context.mode != ("EDIT_MESH" if m == "EDIT" else m):
        bpy.ops.object.mode_set(mode=m)


def activate(obj):
    mode("OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def pick(obj, faces):
    activate(obj)
    mode("EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT")
    mode("OBJECT")
    obj.data.polygons.foreach_set("select", faces)
    mode("EDIT")


def render(obj, spot, size, path):
    """Pixels of the ground seen from above, unlit."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 4
    scene.cycles.use_denoising = False
    scene.cycles.transparent_max_bounces = 32
    scene.render.resolution_x = scene.render.resolution_y = 128
    scene.render.filepath = str(path)
    if scene.camera is None or scene.camera.name != "Above":
        scene.camera = bpy.data.objects.new("Above", bpy.data.cameras.new("Above"))
        scene.collection.objects.link(scene.camera)
        scene.camera.data.type = "ORTHO"
        scene.camera.data.clip_end = 1000
    scene.camera.location = (spot[0], spot[1], spot[2] + 50)
    scene.camera.data.ortho_scale = size
    others = [o for o in scene.objects if o != obj and not o.hide_render]
    for o in others:
        o.hide_render = True
    bpy.ops.render.render(write_still=True)
    for o in others:
        o.hide_render = False
    img = bpy.data.images.load(str(path), check_existing=False)
    px = np.empty(len(img.pixels), np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(-1, 4)[:, :3]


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

    addon = next(n for n in sys.modules if n.endswith("madagascar_bsp"))
    ground, paint = sys.modules[addon + ".ground"], sys.modules[addon + ".paint"]
    ops = bpy.ops.madagascar
    opaque = next(level.glob("*_Opaque.bsp"))
    files = {"directory": str(level) + "/", "files": [{"name": opaque.name}]}
    bpy.ops.import_scene.madagascar_bsp(**files)
    obj = bpy.data.objects[opaque.stem]
    me = obj.data
    assert ground.is_merged(obj)

    def mask():
        return get(me.attributes[ground.MASK].data, "value")

    def export(name):
        activate(obj)
        before = len(bpy.data.meshes)
        r = bpy.ops.export_scene.madagascar_bsp(
            filepath=str(out / name / "x.bsp"), use_selection=True
        )
        assert r == {"FINISHED"} and ground.is_merged(obj)
        assert len(bpy.data.meshes) == before, "temporary mesh left behind"
        world = load_bsp(out / name / opaque.name)
        lv = np.array([material_fields(m).tfb_unknown_2d8 for m in world.material_list.materials])
        mesh = world_to_mesh(world)[0]
        return mesh, lv[mesh.tri_material]

    def lying(mesh, lv):
        """Every layer triangle has to lie exactly on a base triangle."""
        def rows(sel):
            p = np.sort(np.round(mesh.positions[mesh.tris[sel]], 2) + 0.0, axis=1)
            return {r.tobytes() for r in p}
        return rows(lv > 0) <= rows(lv == 0)

    n0, m0 = len(me.polygons), mask()
    copies = sum(int((m0 >> k & 1).sum()) for k in range(1, 9))
    mesh, lv = export("plain")
    assert mesh.num_triangles == n0 + copies and (lv > 0).sum() >= copies and lying(mesh, lv)

    # 1. the preview looks like the stacked copies
    bpy.context.view_layer.update()
    faces = np.nonzero(m0)[0]
    centre = get(me.polygons, "center", 3, np.float32)
    up = faces[get(me.polygons, "normal", 3, np.float32)[faces, 2] > 0.95]
    f = up[np.argsort(centre[up, 2])[len(up) // 2]]
    spot = obj.matrix_world @ me.polygons[int(f)].center
    merged = render(obj, spot, 30, out / "merged.png")
    assert merged.std() > 0.01, "nothing to see"
    ground.open_up(obj)
    assert not ground.is_merged(obj) and len(me.polygons) == n0 + copies
    # Cycles cannot sort faces at the same place: lift every copy a little
    co = get(me.vertices, "co", 3, np.float32)
    lv = np.array([s.material.madagascar_rw.tfb_unknown_2d8 for s in obj.material_slots])
    lift = np.repeat(lv[get(me.polygons, "material_index")], get(me.polygons, "loop_total"))
    high = co.copy()
    np.maximum.at(high[:, 2], get(me.loops, "vertex_index"), co[get(me.loops, "vertex_index"), 2] + lift * 0.5)
    me.vertices.foreach_set("co", high.ravel())
    me.update()
    split = render(obj, spot, 30, out / "split.png")
    me.vertices.foreach_set("co", co.ravel())
    me.update()
    ground.join(obj)
    assert ground.is_merged(obj) and len(me.polygons) == n0 and (mask() == m0).all()
    diff = np.abs(merged - split)
    print(f"preview difference: mean {diff.mean():.4f}, max {diff.max():.3f}")
    assert diff.mean() < 0.01, diff.mean()

    # 2. move, subdivide and extrude the ground: the copies follow
    sel = np.zeros(n0, bool)
    sel[f] = True
    pick(obj, sel)
    bm = bmesh.from_edit_mesh(me)
    for v in bm.verts:
        if v.select:
            v.co.z += 100
    bmesh.update_edit_mesh(me)
    mesh, lv = export("moved")
    assert mesh.num_triangles == n0 + copies and lying(mesh, lv)
    pick(obj, sel)
    bpy.ops.mesh.subdivide(number_cuts=2)
    bpy.ops.mesh.extrude_region_move(TRANSFORM_OT_translate={"value": (0, 0, 1)})
    mode("OBJECT")
    m = mask()
    now = sum(int(((m >> k & 1) * (get(me.polygons, "loop_total") - 2)).sum()) for k in range(1, 9))
    assert now > copies, "new faces keep the layers"
    mesh, lv = export("edited")
    assert lying(mesh, lv)
    # with a modifier
    mod = obj.modifiers.new("Tri", "TRIANGULATE")
    mesh2, lv2 = export("modifier")
    assert lying(mesh2, lv2) and (lv2 > 0).sum() == (lv > 0).sum()
    obj.modifiers.remove(mod)

    # 3. the layer tools, from Edit Mode
    n1 = len(me.polygons)
    plain = np.nonzero(mask() == 0)[0][:6]
    sel = np.zeros(n1, bool)
    sel[plain] = True
    pick(obj, sel)
    assert ops.add_layer(texture="grass6", opacity=0.5) == {"FINISHED"}
    assert bpy.context.mode == "EDIT_MESH"
    slot = obj.active_material_index
    mode("OBJECT")
    assert ground.is_merged(obj) and len(me.polygons) == n1
    assert (get(me.polygons, "select", 1, bool) == sel).all(), "selection kept"
    assert (mask()[plain] == 2).all()
    corners = np.repeat(sel, get(me.polygons, "loop_total"))

    def alpha():
        a = me.color_attributes[ground.color_name(1)]
        return np.round(get(a.data, "color_srgb", 4, np.float32)[corners, 3] * 255)

    assert set(alpha()) == {128}
    mode("EDIT")
    assert ops.fill_layer(opacity=1.0) == {"FINISHED"}
    mode("OBJECT")
    assert set(alpha()) == {255}
    mode("EDIT")
    base = ground.layers.run_slots(obj, slot)[0]
    assert ops.select_layer(slot=slot) == {"FINISHED"}
    assert me.uv_layers.active.name == "Layer 2"
    assert ops.select_layer(slot=base) == {"FINISHED"}
    assert me.uv_layers.active.name == "UVMap"
    assert ops.remove_layer(slot=slot) == {"FINISHED"}
    mode("OBJECT")
    assert (mask()[plain] == 0).all() and len(me.polygons) == n1

    # 4. the brush
    activate(obj)
    before = mask()
    painter = paint.Painter(bpy.context, "SNOW")
    p = obj.matrix_world.inverted() @ spot
    surface = painter._surface(obj.name)
    assert ground.TEMPORARY in me and not ground.is_merged(obj)
    assert surface is not None and p is not None
    # what an undo in the middle leaves behind is merged again
    painter.finish()
    assert ground.is_merged(obj) and ground.TEMPORARY not in me
    assert (mask() == before).all()
    ground.open_up(obj)
    ground._repair()
    assert ground.is_merged(obj) and (mask() == before).all()

    # 5. all vertex colours at once: the layers too, but not their opacity
    name = ground.color_name(1)
    old = get(me.color_attributes[name].data, "color_srgb", 4, np.float32)
    ground.bpy_convert.set_vertex_colors(me, rgb=(1.0, 0.0, 0.0))
    new = get(me.color_attributes[name].data, "color_srgb", 4, np.float32)
    assert np.allclose(new[:, :3], (1, 0, 0)) and np.allclose(new[:, 3], old[:, 3])

    # 6. an old file with stacked copies
    bpy.data.objects.remove(obj)
    bpy.ops.import_scene.madagascar_bsp(**files, merge_layers=False)
    obj = next(o for o in bpy.data.objects if o.name.startswith(opaque.stem))
    me = obj.data
    assert not ground.is_merged(obj) and len(me.polygons) == n0 + copies
    activate(obj)
    assert ops.merge_layers() == {"FINISHED"}
    assert ground.is_merged(obj) and len(me.polygons) == n0
    print("GROUND PASS")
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
