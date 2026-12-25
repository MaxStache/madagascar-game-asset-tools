"""Small animated pictures in the panels: a texture with its tint and its movement."""

import time

import bpy
import bpy.utils.previews
import numpy as np
from bpy.app.handlers import persistent

SIZE = 128  # pixels of the longer side
RATE = 1 / 24

_previews = None
_pixels = {}  # image name -> small copy, rows from the bottom
_shown = {}  # icon -> what it shows and when a panel last drew it


def uv_offset(anim, t: float):
    """What the game adds to the UVs after ``t`` seconds (in Blender's V direction)."""
    scroll, sway, freq, phase = (np.array(anim[i : i + 2], np.float64) for i in (0, 2, 4, 6))
    return t * scroll + np.sin(t * freq + phase) * sway


def _small(image):
    """The texture at preview size."""
    found = _pixels.get(image.name)
    if found is None:
        w, h = image.size
        if not w or not h:
            return None
        full = np.empty(w * h * 4, np.float32)
        image.pixels.foreach_get(full)
        full = full.reshape(h, w, 4)
        step = max(max(w, h) // SIZE, 1)
        full = full[: h // step * step, : w // step * step]  # average blocks of pixels
        found = full.reshape(full.shape[0] // step, step, -1, step, 4).mean(axis=(1, 3))
        _pixels[image.name] = found
    return found


def frame(source, tint, offset):
    """RGBA picture: the texture moved by a UV offset, tinted, over a checkerboard."""
    h, w = source.shape[:2]
    moved = source
    for axis, size, value in ((1, w, offset[0]), (0, h, offset[1])):
        shift = float(value) % 1.0 * size
        whole, part = int(shift), shift % 1.0
        moved = np.roll(moved, -whole, axis)
        if part > 1e-3:  # between two pixels: slow movement stays smooth
            moved = moved * (1 - part) + np.roll(moved, -1, axis) * part
    alpha = moved[:, :, 3:] * (tint[3] if len(tint) > 3 else 1.0)
    y, x = np.ogrid[:h, :w]
    board = np.where((x // 8 + y // 8) % 2, 0.42, 0.3)[:, :, None]
    out = np.ones((h, w, 4), np.float32)
    out[:, :, :3] = moved[:, :, :3] * np.array(tint[:3]) * alpha + board * (1 - alpha)
    return np.clip(out, 0.0, 1.0)


def _render(key) -> None:
    item = _shown[key]
    offset = uv_offset(item["anim"], time.perf_counter()) if item["anim"] else (0.0, 0.0)
    picture = frame(item["source"], item["tint"], offset)
    preview = _previews[key]
    size = (picture.shape[1], picture.shape[0])
    if tuple(preview.image_size) != size:
        preview.image_size = size
    preview.image_pixels_float.foreach_set(picture.ravel())


def draw(layout, kind: str, image, tint, anim=None, scale=5.0) -> bool:
    """Show the picture. ``anim``: the eight UV animation values, None if it stands still."""
    if image is None or _previews is None:
        return False
    source = _small(image)
    if source is None:
        return False
    area, region = bpy.context.area, bpy.context.region
    where = (area.type, region.type) if area and region else None
    key = f"{kind} {where}"
    tint, anim = tuple(tint), tuple(anim) if anim and any(anim) else None
    old = _shown.get(key)
    item = {"source": source, "tint": tint, "anim": anim, "where": where}
    changed = old is None or old["source"] is not source or (old["tint"], old["anim"]) != (tint, anim)
    _shown[key] = item
    item["drawn"] = time.perf_counter()
    if key not in _previews:
        _previews.new(key)
    if changed:
        _render(key)
    if anim and not bpy.app.timers.is_registered(_tick):
        bpy.app.timers.register(_tick, first_interval=RATE)
    layout.template_icon(_previews[key].icon_id, scale=scale)
    return True


def _tick():
    """Next picture of everything that moves. Ends when no panel shows one any more."""
    from . import paint

    now = time.perf_counter()
    if paint.stroking():  # leave all the time to the brush
        for item in _shown.values():
            item["drawn"] = now
        return 0.2
    moving = {k: i for k, i in _shown.items() if i["anim"] and now - i["drawn"] < 1.0}
    if not moving:
        return None
    for key in moving:
        _render(key)
    places = {i["where"] for i in moving.values()}
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            for region in area.regions:
                if (area.type, region.type) in places:
                    region.tag_redraw()
    return RATE


@persistent
def forget(*_args) -> None:
    """The textures have changed."""
    _pixels.clear()
    _shown.clear()


def register():
    global _previews
    _previews = bpy.utils.previews.new()
    bpy.app.handlers.load_post.append(forget)


def unregister():
    global _previews
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
    bpy.app.handlers.load_post.remove(forget)
    forget()
    bpy.utils.previews.remove(_previews)
    _previews = None
