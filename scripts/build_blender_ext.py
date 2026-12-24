"""Build the Blender extension zip (madformats bundled as a wheel).

    uv run scripts/build_blender_ext.py [--blender PATH] [--output-dir dist]

1. builds the madformats wheel into packages/blender_madagascar/wheels/
2. writes that wheel into blender_manifest.toml (``wheels = [...]``)
3. runs ``blender --command extension build``

Only numpy is needed at runtime on the BSP/TXD path, and Blender ships it, so
the wheel's other dependencies are not bundled (Blender installs listed wheels
without resolving dependencies).
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXT = ROOT / "packages" / "blender_madagascar"
WHEELS = EXT / "wheels"
MANIFEST = EXT / "blender_manifest.toml"

BLENDER_CANDIDATES = [
    os.environ.get("BLENDER", ""),
    "/Applications/Blender.app/Contents/MacOS/Blender",
    "/Applications/Blender 4.2.app/Contents/MacOS/Blender",
    shutil.which("blender") or "",
]


def find_blender(explicit: str | None) -> str:
    for c in [explicit or "", *BLENDER_CANDIDATES]:
        if c and Path(c).exists():
            return c
    sys.exit("Blender not found: pass --blender or set BLENDER")


def build_wheel() -> Path:
    if WHEELS.exists():
        shutil.rmtree(WHEELS)
    WHEELS.mkdir(parents=True)
    subprocess.run(
        ["uv", "build", "--wheel", "--package", "madformats", "--out-dir", str(WHEELS)],
        cwd=ROOT,
        check=True,
    )
    wheels = sorted(WHEELS.glob("madformats-*.whl"))
    if len(wheels) != 1:
        sys.exit(f"expected one madformats wheel, got {wheels}")
    for extra in WHEELS.iterdir():  # uv may leave a .gitignore etc.
        if extra not in wheels:
            extra.unlink() if extra.is_file() else shutil.rmtree(extra)
    return wheels[0]


def update_manifest(wheel: Path) -> None:
    text = MANIFEST.read_text()
    entry = f'wheels = ["./wheels/{wheel.name}"]'
    text, n = re.subn(r"(?m)^wheels\s*=\s*\[.*?\]", entry, text, flags=re.DOTALL)
    if n != 1:
        sys.exit("blender_manifest.toml: no 'wheels = [...]' line to update")
    MANIFEST.write_text(text)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--blender", help="Blender executable")
    ap.add_argument("--output-dir", default=str(ROOT / "dist"))
    args = ap.parse_args()

    wheel = build_wheel()
    update_manifest(wheel)
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            find_blender(args.blender),
            "--factory-startup",
            "--command",
            "extension",
            "build",
            "--source-dir",
            str(EXT),
            "--output-dir",
            str(out),
        ],
        check=True,
    )
    print(f"extension written to {out}")


if __name__ == "__main__":
    main()
