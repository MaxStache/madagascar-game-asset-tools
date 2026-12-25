"""Headless Blender: a TXD with custom textures can be imported again and again.

    uv run python tests/blender/run_txd.py --make --level Levels/golf --out <dir>
    BLENDER_USER_RESOURCES=<scratch dir> blender -b --factory-startup \
        --python tests/blender/run_txd.py -- --zip <ext.zip> --level Levels/golf --out <dir>

The first command (outside Blender) writes two versions of the level TXD: a new
texture CUSTOM and a replaced grass6. The second imports both and checks the
images, materials, saving and the exported name. Exits non-zero on failure.
"""

import argparse
import sys
from pathlib import Path


def parse_args(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--make", action="store_true")
    ap.add_argument("--zip")
    ap.add_argument("--level", required=True)
    ap.add_argument("--out", required=True)
    return ap.parse_args(argv)


def make(level: Path, out: Path) -> None:
    from madformats.lib.rwConstants import DEFAULT_VERSION_STAMP
    from madformats.sections.TEXTURENATIVE_0015 import create_texture
    from madformats.txd import load_txd

    out.mkdir(parents=True, exist_ok=True)
    for version, color, size in ((1, (255, 0, 0, 255), 32), (2, (0, 0, 255, 255), 64)):
        txd = load_txd(next(level.glob("*TD_LEVEL*.txd")))
        plain = bytes(color) * (size * size)
        i = next(i for i, t in enumerate(txd.textures) if t.struct.name == "grass6")
        txd.textures[i] = create_texture(name="grass6", rgba=plain, width=size, height=size)
        txd.add_texture(create_texture(name="CUSTOM", rgba=plain, width=size, height=size))
        with open(out / f"v{version}.txd", "wb") as f:
            txd.write(f, DEFAULT_VERSION_STAMP)


def main(args) -> int:
    import bpy

    level, out = Path(args.level).resolve(), Path(args.out).resolve()
    bpy.ops.extensions.package_install_files(
        filepath=str(Path(args.zip).resolve()), repo="user_default", enable_on_install=True
    )
    from madformats.bsp import load_bsp

    opaque = next(level.glob("*_Opaque.bsp"))
    bpy.ops.import_scene.madagascar_bsp(directory=str(level) + "/", files=[{"name": opaque.name}])

    def look(img):
        px = list(img.pixels[:4])
        return tuple(img.size), tuple(round(v) for v in px)

    obj = bpy.context.object
    grass = next(
        s.material for s in obj.material_slots if s.material.madagascar_rw.texture_name == "grass6"
    )
    other = next(
        s.material for s in obj.material_slots if s.material.madagascar_rw.texture_name == "GRYDIRT2"
    )
    # a name that is not loaded yet shows the placeholder until the TXD has it
    other.madagascar_rw.texture_name = "custom"
    node = lambda m: m.node_tree.nodes["RW Texture"].image  # noqa: E731
    assert "madagascar_placeholder" in node(other)
    before = node(grass)

    assert bpy.ops.import_scene.madagascar_txd(filepath=str(out / "v1.txd")) == {"FINISHED"}
    assert node(grass) == before and look(before) == ((32, 32), (1, 0, 0, 1)), look(before)
    assert look(node(other)) == ((32, 32), (1, 0, 0, 1)) and "madagascar_placeholder" not in node(other)
    n = len(bpy.data.images)

    assert bpy.ops.import_scene.madagascar_txd(filepath=str(out / "v2.txd")) == {"FINISHED"}
    assert len(bpy.data.images) == n, "no duplicates"
    assert look(node(grass)) == look(node(other)) == ((64, 64), (0, 0, 1, 1))

    blend = str(out / f"saved{bpy.app.version[0]}.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend)
    bpy.ops.wm.open_mainfile(filepath=blend)
    assert len([i for i in bpy.data.images if "madagascar_texture" in i]) >= 227, "unused ones are kept"
    img = next(i for i in bpy.data.images if i.get("madagascar_texture") == "grass6")
    assert look(img) == ((64, 64), (0, 0, 1, 1)), look(img)

    folder = out / f"export{bpy.app.version[0]}"
    folder.mkdir(exist_ok=True)
    bpy.ops.export_scene.madagascar_bsp(filepath=str(folder / "x.bsp"), use_selection=False)
    mats = load_bsp(folder / opaque.name).material_list.materials
    assert "custom" in [m.texture.diffuseTextureName.content for m in mats if m.texture]

    try:
        bpy.ops.import_scene.madagascar_txd(filepath=str(level / opaque.name))
    except RuntimeError as exc:
        assert "Could not read" in str(exc)
    else:
        raise AssertionError("a file that is no TXD must be refused")
    print("[txd] ALL OK")
    return 0


if __name__ == "__main__":
    if "--make" in sys.argv:
        a = parse_args(sys.argv[1:])
        make(Path(a.level), Path(a.out))
        sys.exit()
    code = 1
    try:
        code = main(parse_args(sys.argv[sys.argv.index("--") + 1 :]))
    except Exception:  # noqa: BLE001
        import traceback

        traceback.print_exc()
    sys.stdout.flush()
    import os

    os._exit(code)
