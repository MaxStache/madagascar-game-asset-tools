"""Headless Blender: moving textures (TFB UV animation).

    BLENDER_USER_RESOURCES=<scratch dir> blender -b --factory-startup \
        --python tests/blender/run_motion.py -- --zip <ext.zip> --level Levels/golf --out <dir>

Exits non-zero on failure.
"""

import argparse
import math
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


def near(a, b, eps=1e-4):
    return all(abs(x - y) < eps for x, y in zip(a, b, strict=True))


def offset(mat, frame):
    """What the preview adds to the UVs at a frame."""
    bpy.context.scene.frame_set(frame)
    tree = mat.node_tree.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return tuple(tree.nodes["Texture Motion"].inputs[1].default_value)[:2]


def game(anim, t):
    return [t * anim[i] + math.sin(t * anim[4 + i] + anim[6 + i]) * anim[2 + i] for i in (0, 1)]


def main() -> int:
    args = parse_args()
    level, out = Path(args.level).resolve(), Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    bpy.ops.extensions.package_install_files(
        filepath=str(Path(args.zip).resolve()), repo="user_default", enable_on_install=True
    )
    from madformats.bsp import load_bsp
    from madformats.worldbuild.materials import material_fields

    trans = next(level.glob("*_Trans.bsp"))
    bpy.ops.import_scene.madagascar_bsp(
        directory=str(level) + "/", files=[{"name": trans.name}]
    )
    obj = bpy.data.objects[trans.stem]
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    def fields(path):
        return [
            (f.tfb_flags, f.tfb_uv_anim) for f in map(material_fields, load_bsp(path).material_list.materials)
        ]

    def export(name):
        r = bpy.ops.export_scene.madagascar_bsp(filepath=str(out / name / "x.bsp"), use_selection=True)
        assert r == {"FINISHED"}
        for m in load_bsp(out / name / trans.name).material_list.materials:
            f = material_fields(m)  # like in all shipped levels
            assert ("MatFX rwMATFXEFFECTUVTRANSFORM" in f.info) == bool(f.tfb_flags & 2), f
        return fields(out / name / trans.name)

    # looking at the values changes nothing: bit-identical after export
    old = fields(trans)
    moving = [i for i, (flags, _) in enumerate(old) if flags & 3 == 3]
    assert len(moving) > 5
    for i, slot in enumerate(obj.material_slots):
        p = slot.material.madagascar_rw
        assert p.motion == (i in moving)
        _ = (*p.motion_scroll, *p.motion_sway, *p.motion_cycle, *p.motion_phase)
        assert ("Texture Motion" in slot.material.node_tree.nodes) == p.motion
    assert export("same") == old

    # the preview follows the game's formula
    scene = bpy.context.scene
    scene.render.fps, scene.render.fps_base = 30, 1.001
    for i in moving:
        mat = obj.material_slots[i].material
        for frame in (0, 45, 300):
            want = game(old[i][1], frame * 1.001 / 30)
            assert near(offset(mat, frame), want, 1e-3), (mat.name, frame, offset(mat, frame), want)

    # the small preview in the panels moves the texture the same way
    swatch = next(m for n, m in sys.modules.items() if n.endswith("madagascar_bsp.swatch"))
    for i in moving:
        assert near(swatch.uv_offset(old[i][1], 7.3), game(old[i][1], 7.3), 1e-4)
    source = np.random.default_rng(0).random((32, 64, 4), np.float32)
    source[:, :, 3] = 1
    got = swatch.frame(source, (1.0, 0.5, 0.0, 1.0), (0.25, 1.5))
    want = source[(np.arange(32) + 16) % 32][:, (np.arange(64) + 16) % 64]
    assert np.allclose(got[:, :, :3], want[:, :, :3] * (1.0, 0.5, 0.0), atol=1e-5)
    image = bpy.data.images.new("Test", 512, 256)
    assert swatch._small(image).shape == (64, 128, 4)

    # units
    obj.active_material_index = moving[0]
    mat = obj.active_material
    p = mat.madagascar_rw
    p.tfb_uv_anim = (0,) * 8
    p.motion_scroll = (0.25, -0.5)
    p.motion_sway = (0.1, 0.0)
    assert near(p.tfb_uv_anim, (0.25, -0.5, 0.1, 0, 1, 0, 0, 0)), "sway gets a frequency"
    p.motion_cycle = (4.0, 0.0)
    assert near(p.tfb_uv_anim[4:6], (math.pi / 2, 0)) and near(p.motion_cycle, (4.0, 0.0))
    p.motion_phase = (0.0, math.radians(90))
    before = p.tfb_uv_anim[4]
    p.motion_cycle[1] = 2.0
    assert p.tfb_uv_anim[4] == before and near(p.motion_cycle, (4.0, 2.0)), "one axis at a time"
    assert near(offset(mat, 100), game(p.tfb_uv_anim, 100 * 1.001 / 30), 1e-3)

    def drivers():
        """Of the material itself; it also moves the layers above it."""
        found = [d.data_path for d in mat.node_tree.animation_data.drivers]
        for path in found:
            mat.node_tree.path_resolve(path)  # fails for a leftover
        return [path for path in found if '"Texture Motion"' in path]

    assert len(drivers()) == 2, "no leftover drivers"

    # off and on: the values are kept, other flags are not touched
    flags = p.tfb_flags
    p.motion = False
    assert p.tfb_flags == flags & ~2 and "Texture Motion" not in mat.node_tree.nodes
    assert not drivers()
    p.motion = True
    assert p.tfb_flags == flags and near(p.motion_scroll, (0.25, -0.5))
    assert bpy.ops.madagascar.motion_preset(preset="FALL") == {"FINISHED"}
    assert near(p.motion_scroll, (0.0, 1.1))
    new = export("edited")
    assert near(new[moving[0]][1], p.tfb_uv_anim, 1e-7)
    # identical materials of a level are one Blender material: they change together
    for i, slot in enumerate(obj.material_slots):
        assert new[i] == (new[moving[0]] if slot.material == mat else old[i]), i

    # switched off, and on for a material that was still in the original
    still = next(i for i in range(len(old)) if i not in moving)
    p.motion = False
    obj.material_slots[still].material.madagascar_rw.motion = True
    new = export("swapped")
    assert not new[moving[0]][0] & 2 and new[still][0] & 3 == 3
    p.motion = True

    # after saving and loading
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "motion.blend"))
    bpy.ops.wm.open_mainfile(filepath=str(out / "motion.blend"))
    mat = bpy.data.objects[trans.stem].material_slots[moving[0]].material
    assert near(offset(mat, 60), (0.0, 60 * 1.001 / 30 * 1.1), 1e-3)
    print("[motion] ALL OK")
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
