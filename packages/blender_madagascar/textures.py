"""Texture lookup: TXD next to the BSP (+ extra paths), decoded into packed images."""

from pathlib import Path

import bpy
import numpy as np

IMAGE_TAG = "madagascar_texture"  # custom property on images we created
PLACEHOLDER_TAG = "madagascar_placeholder"


def find_txds(bsp_path: str | Path, extra_paths: str = "") -> list[Path]:
    """Level TXDs beside the BSP first, then extra paths (dirs or files,
    separated by ';')."""
    out: list[Path] = []
    folder = Path(bsp_path).parent
    out += sorted(folder.glob("*TD_LEVEL*.txd"))
    out += sorted(p for p in folder.glob("*.txd") if p not in out)
    for part in extra_paths.split(";"):
        part = part.strip()
        if not part:
            continue
        p = Path(bpy.path.abspath(part))
        if p.is_dir():
            out += sorted(p.glob("*.txd"))
        elif p.is_file():
            out.append(p)
    seen: set[Path] = set()
    unique = []
    for p in out:
        r = p.resolve()
        if r not in seen:
            seen.add(r)
            unique.append(p)
    return unique


class TextureLibrary:
    """Lazy index of native textures by lower-case name over several TXDs."""

    def __init__(self, txd_paths: list[Path]):
        self.paths = list(txd_paths)
        self._loaded: set[Path] = set()
        self._index: dict[str, object] = {}

    def _load(self, path: Path) -> None:
        if path in self._loaded:
            return
        self._loaded.add(path)
        from madformats.txd import load_txd

        try:
            txd = load_txd(path)
        except Exception as exc:  # noqa: BLE001  # a broken TXD must not stop the import
            print(f"[madagascar] could not read {path}: {exc}")
            return
        for tex in txd.textures:
            self._index.setdefault(tex.struct.name.lower(), tex)

    def get(self, name: str):
        key = name.lower()
        for path in self.paths:
            if key in self._index:
                break
            self._load(path)
        return self._index.get(key)


def _existing(name: str):
    img = bpy.data.images.get(name)
    if img is not None and (IMAGE_TAG in img or PLACEHOLDER_TAG in img):
        return img
    for img in bpy.data.images:
        if img.get(IMAGE_TAG, "").lower() == name.lower():
            return img
    return None


def get_image(name: str, library: TextureLibrary | None):
    """Image for an RW texture name: an existing one, decoded from the TXDs
    (packed into the .blend), or a magenta placeholder."""
    if not name:
        return None
    img = _existing(name)
    if img is not None and not (PLACEHOLDER_TAG in img and library is not None and library.get(name)):
        return img
    tex = library.get(name) if library is not None else None
    if tex is None:
        return img or _placeholder(name)
    try:
        rgba = tex.decode(0)
    except Exception as exc:  # noqa: BLE001
        print(f"[madagascar] could not decode texture {name}: {exc}")
        return img or _placeholder(name)
    w, h = tex.struct.width, tex.struct.height
    if tex.struct.mipmaps:
        w, h = tex.struct.mipmaps[0].width or w, tex.struct.mipmaps[0].height or h
    pixels = np.frombuffer(rgba, dtype=np.uint8)[: w * h * 4].reshape(h, w, 4)
    pixels = pixels[::-1].astype(np.float32) / 255.0  # Blender rows are bottom-up

    if img is not None:  # replace a placeholder in place, keeping users
        img.scale(w, h)
        del img[PLACEHOLDER_TAG]
    else:
        img = bpy.data.images.new(tex.struct.name, w, h, alpha=True)
    img.pixels.foreach_set(pixels.ravel())
    img[IMAGE_TAG] = tex.struct.name
    img.pack()
    return img


def _placeholder(name: str):
    img = bpy.data.images.new(name, 8, 8, alpha=True)
    checker = np.indices((8, 8)).sum(axis=0) % 2
    px = np.zeros((8, 8, 4), np.float32)
    px[..., 0] = 1.0
    px[..., 2] = np.where(checker, 1.0, 0.0)
    px[..., 3] = 1.0
    img.pixels.foreach_set(px.ravel())
    img[PLACEHOLDER_TAG] = True
    img.pack()
    return img
