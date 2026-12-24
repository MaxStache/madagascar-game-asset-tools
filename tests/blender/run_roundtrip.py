"""Headless Blender round trip of the Madagascar BSP extension.

    BLENDER_USER_RESOURCES=<scratch dir> blender -b --factory-startup \
        --python tests/blender/run_roundtrip.py -- \
        --zip dist/madagascar_bsp-0.1.0.zip --level Levels/golf --out <scratch>/out

Installs the built extension into the (isolated) user repository, imports
every BSP of the level, saves and reopens the .blend (the stored world data
must survive), exports everything, and compares each exported world with the
original: same triangles (positions, prelit, UVs, materials, TFB weights and
sector flags), same material list and world extension bytes, and a valid
sector tree / strips / collision tree. Exits non-zero on any failure.
"""

import argparse
import sys
import time
from collections import Counter
from pathlib import Path

import bpy


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", required=True)
    ap.add_argument("--level", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", default="", help="substring filter on file names")
    return ap.parse_args(argv)


def install(zip_path: Path) -> None:
    bpy.ops.extensions.package_install_files(
        filepath=str(zip_path), repo="user_default", enable_on_install=True
    )
    assert hasattr(bpy.ops.import_scene, "madagascar_bsp"), "extension did not register"


def triangle_multiset(mesh) -> Counter:
    import numpy as np

    cols = [mesh.positions.view(np.uint32)]
    if mesh.colors is not None:
        cols.append(mesh.colors.view(np.uint32).reshape(-1, 1))
    if mesh.uvs is not None:
        cols.append(mesh.uvs.view(np.uint32))
    for key in sorted(mesh.weights):
        w = mesh.weights[key].copy()
        bits = w.view(np.uint32).copy()
        bits[np.isnan(w)] = 0x7FC00000
        cols.append(bits.reshape(-1, 1))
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


def compare(original: Path, exported: Path) -> list[str]:
    from madformats.bsp import load_bsp
    from madformats.worldbuild import world_to_mesh
    from madformats.worldbuild.serialize import chunk_to_bytes
    from madformats.worldbuild.validate import validate_world

    errors = []
    a, b = load_bsp(original), load_bsp(exported)
    ma, ta = world_to_mesh(a)
    mb, tb = world_to_mesh(b)
    if triangle_multiset(ma) != triangle_multiset(mb):
        errors.append("triangles differ")
    for what in ("material_list", "world_extension"):
        if chunk_to_bytes(getattr(ta, what), ta.stamp) != chunk_to_bytes(getattr(tb, what), tb.stamp):
            errors.append(f"{what} differs")
    if a.struct.worldFlags.encode() | 0x40000000 != b.struct.worldFlags.encode():
        errors.append("world flags differ")
    if ta.is_collision != tb.is_collision:
        errors.append("collision flag differs")
    errors += [f"validate: {e}" for e in validate_world(b)[:5]]
    return errors


def main() -> int:
    args = parse_args()
    level, out = Path(args.level).resolve(), Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    install(Path(args.zip).resolve())

    files = sorted(p for p in level.glob("*.bsp") if args.only in p.name)
    t0 = time.perf_counter()
    res = bpy.ops.import_scene.madagascar_bsp(
        directory=str(level) + "/",
        files=[{"name": p.name} for p in files],
        scale=0.01,
    )
    assert res == {"FINISHED"}, res
    print(f"[rt] imported {len(files)} file(s) in {time.perf_counter() - t0:.1f}s")

    failures = []
    objs = [o for o in bpy.data.objects if o.madagascar_bsp.is_bsp]
    if len(objs) != len(files):
        failures.append(f"{len(objs)} objects for {len(files)} files")

    # textures packed, collision surfaces mapped
    for img in bpy.data.images:
        if img.get("madagascar_texture") and img.packed_file is None:
            failures.append(f"image {img.name} not packed")
    placeholders = [i.name for i in bpy.data.images if i.get("madagascar_placeholder")]
    if placeholders:
        print(f"[rt] placeholders: {placeholders}")
    for o in objs:
        if o.madagascar_bsp.variant == "Col":
            for slot in o.material_slots:
                if slot.material is None or slot.material.madagascar_rw.col_surface < 0:
                    failures.append(f"{o.name}: slot without surface id")

    # the stored world data must survive save + reopen
    blend = out / "roundtrip.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    bpy.ops.wm.open_mainfile(filepath=str(blend))

    for o in bpy.data.objects:
        o.select_set(o.madagascar_bsp.is_bsp)
    t0 = time.perf_counter()
    res = bpy.ops.export_scene.madagascar_bsp(
        filepath=str(out / "x.bsp"), use_selection=False, use_source_names=True
    )
    assert res == {"FINISHED"}, res
    print(f"[rt] exported in {time.perf_counter() - t0:.1f}s")

    for p in files:
        errs = compare(p, out / p.name)
        print(f"[rt] {p.name}: {'OK' if not errs else errs}")
        failures += [f"{p.name}: {e}" for e in errs]

    if failures:
        print("[rt] FAILED")
        for f in failures:
            print("   ", f)
        return 1
    print("[rt] ALL OK")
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
