"""One mesh for layered ground.

The game wants a copy of the faces for every blended texture layer (see layers.py), and
separate vertices wherever a colour or UV changes. That is no fun to edit, so in Blender
the copies are merged into the base faces and the vertices are joined:

  'madagascar_layers'      INT face attribute: bit n is set if the face has layer n
  'Layer 2', 'Layer 3'...  UV map of the layer
  'Layer 2 Color' ...      BYTE_COLOR corner attribute: its vertex colour and opacity
  'rw_uv_u.1' ...          the RW UVs as read, like 'rw_uv_u' (see bpy_convert.py)

The textures stay in the material slots after the base material. ``split`` makes the
copies again: for the export, and for tools that work on them.
"""

import bpy
import numpy as np
from bpy.app.handlers import persistent

from . import bpy_convert, layers, materials
from .bpy_convert import PRELIT, RAW_U, RAW_V, SECTOR_FLAGS, UVMAP, WEIGHT_PREFIX
from .props import layer_of, material_fields_from_props

MASK = "madagascar_layers"
TEMPORARY = "madagascar_split"  # mesh property: split only while a tool runs

_TYPES = {
    "FLOAT": ("value", 1, np.float32),
    "INT": ("value", 1, np.int32),
    "INT8": ("value", 1, np.int32),
    "BOOLEAN": ("value", 1, bool),
    "FLOAT2": ("vector", 2, np.float32),
    "FLOAT_VECTOR": ("vector", 3, np.float32),
    "FLOAT_COLOR": ("color", 4, np.float32),
    "BYTE_COLOR": ("color_srgb", 4, np.float32),
    "INT16_2D": ("value", 2, np.int32),
    "INT32_2D": ("value", 2, np.int32),
    "QUATERNION": ("value", 4, np.float32),
}


def uv_name(level: int) -> str:
    return f"Layer {level + 1}" if level else UVMAP


def color_name(level: int) -> str:
    return f"Layer {level + 1} Color" if level else PRELIT


def is_merged(obj) -> bool:
    return obj is not None and obj.type == "MESH" and MASK in obj.data.attributes


# --- mesh arrays


def _get(items, name, n=1, dtype=np.int32):
    out = np.empty(len(items) * n, dtype)
    items.foreach_get(name, out)
    return out.reshape(-1, n) if n > 1 else out


def _read(me, name):
    a = me.attributes[name]
    prop, n, dtype = _TYPES[a.data_type]
    return _get(a.data, prop, n, dtype)


def _write(me, name, values, kind=None, domain=None):
    """Set an attribute; with ``kind`` and ``domain`` it is created or replaced."""
    if kind is not None:
        if name in me.attributes:
            me.attributes.remove(me.attributes[name])
        me.attributes.new(name, kind, domain)
    a = me.attributes[name]
    prop, _, dtype = _TYPES[a.data_type]
    a.data.foreach_set(prop, np.ascontiguousarray(values, dtype).ravel())


def _corner_colors(me):
    """The prelit colours per face corner."""
    attr = me.color_attributes.get(PRELIT)
    if attr is None:
        return np.ones((len(me.loops), 4), np.float32)
    values = bpy_convert._color_values(attr)
    return values[_get(me.loops, "vertex_index")] if attr.domain == "POINT" else values


def _pick(values, source):
    """Values of new elements: copies of old ones (their indices), mixed from three
    (indices and shares), or the old ones and then middles (pairs, step by step)."""
    mix = values.dtype.kind == "f"
    if isinstance(source, tuple):
        index, share = source
        if not mix:
            return values[index[np.arange(len(index)), share.argmax(axis=1)]]
        share = share.reshape(*share.shape, *(1,) * (values.ndim - 1))
        return (values[index] * share).sum(axis=1).astype(values.dtype)
    if isinstance(source, list):
        for a, b in source:
            new = (values[a] + values[b]) / 2 if mix else values[a]
            values = np.concatenate([values, new])
        return values
    return values[source]


def _rebuild(me, verts, corners, loops, faces, joined=None, size=None) -> None:
    """Replace the geometry. New vertices, corners and faces are given as the old ones
    they copy, ``corners`` as new vertex per new corner. Attributes are kept.
    ``joined``: for every old vertex the one that stands for it now.
    Vertices and corners can also be new ones, see ``_pick``; ``size``: corners per face."""
    domains = {"POINT": verts, "CORNER": loops, "FACE": faces}
    kept, edge_kept = [], []
    for a in me.attributes:
        if a.name.startswith(".") or a.name == "position" or a.data_type not in _TYPES:
            continue
        if a.domain == "EDGE":
            edge_kept.append((a.name, a.data_type, _read(me, a.name)))
        elif a.domain in domains:
            kept.append((a.name, a.data_type, a.domain, _pick(_read(me, a.name), domains[a.domain])))
    state = {}
    for what, source in (("vertices", verts), ("polygons", faces)):
        for prop in ("select", "hide"):
            state[what, prop] = _get(getattr(me, what), prop, dtype=bool)
            state[what, prop] = _pick(state[what, prop], source)
    ends = _get(me.edges, "vertices", 2).astype(np.int64)
    for prop in ("select", "hide"):
        edge_kept.append((prop, None, _get(me.edges, prop, dtype=bool)))
    uv = me.uv_layers.active.name if me.uv_layers.active else None
    uv_render = next((u.name for u in me.uv_layers if u.active_render), None)
    color = me.color_attributes.active_color
    color = color.name if color is not None else None
    co = _pick(_get(me.vertices, "co", 3, np.float32), verts)
    if size is None:
        size = _get(me.polygons, "loop_total")[faces]
    if isinstance(verts, list):
        verts = np.arange(len(co))
    count_loops = len(corners)

    me.clear_geometry()
    me.vertices.add(len(verts))
    me.vertices.foreach_set("co", co.ravel())
    me.loops.add(count_loops)
    me.loops.foreach_set("vertex_index", np.asarray(corners, np.int32))
    me.polygons.add(len(faces))
    start = np.concatenate([[0], np.cumsum(size)[:-1]]) if len(size) else size
    me.polygons.foreach_set("loop_start", start.astype(np.int32))
    me.update(calc_edges=True)
    for name, kind, domain, values in kept:
        _write(me, name, values, kind, domain)
    for (what, prop), values in state.items():
        getattr(me, what).foreach_set(prop, values)

    # edges are found again by their ends
    count = len(joined) if joined is not None else int(ends.max(initial=0)) + 1
    count = max(count, int(verts.max(initial=0)) + 1)
    if joined is not None:
        ends = joined[ends]

    def key(pairs):
        return pairs.min(axis=1) * count + pairs.max(axis=1)

    keys, first = np.unique(key(ends), return_index=True)
    if len(keys):
        now = key(np.asarray(verts, np.int64)[_get(me.edges, "vertices", 2)])
        at = np.minimum(np.searchsorted(keys, now), len(keys) - 1)
        found = keys[at] == now
        for name, kind, values in edge_kept:
            new = np.zeros((len(now), *values.shape[1:]), values.dtype)
            new[found] = values[first[at[found]]]
            if kind is None:
                me.edges.foreach_set(name, new)
            elif values.any():
                _write(me, name, new, kind, "EDGE")
    if uv and uv in me.uv_layers:
        me.uv_layers.active = me.uv_layers[uv]
    if uv_render and uv_render in me.uv_layers:
        me.uv_layers[uv_render].active_render = True
    if color and color in me.color_attributes:
        me.color_attributes.active_color = me.color_attributes[color]
    me.update()


# --- merge


def _match(me, slot, level, run):
    """Which base face every layer face lies on: (base face or -1, first corner) per face.
    Two faces match if their corners do, in the same direction."""
    n = len(slot)
    corner = _get(me.loops, "vertex_index")
    start, size = _get(me.polygons, "loop_start"), _get(me.polygons, "loop_total")
    co = _get(me.vertices, "co", 3, np.float32)
    pos = np.unique(np.round(co, 2) + 0.0, axis=0, return_inverse=True)[1].reshape(-1)[corner]
    rnd = np.random.default_rng(0).integers(1, 2**63, (int(pos.max(initial=0)) + 1), dtype=np.uint64)
    shift = np.zeros(n, np.int64)
    key = np.zeros(n, np.uint64)
    flat = np.zeros(n, bool)  # a corner twice
    for k in np.unique(size).tolist():
        faces = np.nonzero(size == k)[0]
        ids = pos[start[faces][:, None] + np.arange(k)]
        turn = ids.argmin(axis=1)
        shift[faces] = turn
        ids = np.take_along_axis(ids, (turn[:, None] + np.arange(k)) % k, axis=1)
        ordered = np.sort(ids, axis=1)
        flat[faces] = (ordered[:, 1:] == ordered[:, :-1]).any(axis=1)
        value = np.full(len(faces), k, np.uint64)
        for i in range(k):
            value = value * np.uint64(0x9E3779B97F4A7C15) + rnd[ids[:, i]]
        key[faces] = value
    group = np.unique(key, return_inverse=True)[1].reshape(-1).astype(np.int64)
    group = group * (int(run.max(initial=0)) + 1) + run
    group = np.unique(group, return_inverse=True)[1].reshape(-1)
    # the same face twice in one layer: first belongs to first, second to second
    order = np.lexsort((np.arange(n), level, group))
    pair = group[order] * (int(level.max(initial=0)) + 1) + level[order]
    new = np.concatenate([[True], pair[1:] != pair[:-1]]) if n else np.zeros(0, bool)
    rank = np.empty(n, np.int64)
    rank[order] = np.arange(n) - np.maximum.accumulate(np.where(new, np.arange(n), 0))
    place = group * (int(rank.max(initial=0)) + 1) + rank

    out = np.full(n, -1, np.int64)
    base = np.nonzero((level == 0) & ~flat)[0]
    top = np.nonzero((level > 0) & ~flat)[0]
    if len(base) and len(top):
        base = base[np.argsort(place[base])]
        at = np.minimum(np.searchsorted(place[base], place[top]), len(base) - 1)
        found = place[base][at] == place[top]
        out[top[found]] = base[at[found]]
    return out, shift, flat


def merge(me) -> int:
    """Merge the layer copies into their base faces and join the vertices.
    Returns the number of copies merged."""
    if MASK in me.attributes or me.shape_keys is not None or not len(me.polygons):
        return 0
    mats = list(me.materials)
    slot = np.clip(_get(me.polygons, "material_index"), 0, max(len(mats) - 1, 0))
    run = layers._runs(mats)[slot] if mats else np.zeros(len(slot), np.int64)
    level = np.array([layer_of(m) for m in mats] or [0], np.int64)[slot]
    # only real layers: part of a run that starts with a base
    level = np.where(run + level == slot, level, 0)
    base, shift, flat = _match(me, slot, level, run)
    corner = _get(me.loops, "vertex_index")
    start, size = _get(me.polygons, "loop_start"), _get(me.polygons, "loop_total")

    top = np.nonzero(base >= 0)[0]
    names = [a.name for a in me.attributes if a.name.startswith(WEIGHT_PREFIX)]
    weights = [_read(me, n).view(np.uint32) for n in names]

    def lines_up(top):
        """Corners of the layer faces, and the base corners below them."""
        n = size[top]
        face = np.repeat(np.arange(len(top)), n)
        step = np.arange(len(face)) - np.repeat(np.cumsum(n) - n, n)
        t, b = top[face], base[top][face]
        return start[t] + (shift[t] + step) % n[face], start[b] + (shift[b] + step) % n[face], face

    if len(top):  # everything that is not stored per layer has to be the same
        up, below, face = lines_up(top)
        same = np.ones(len(up), bool)
        for w in weights:
            same &= w[corner[up]] == w[corner[below]]
        good = np.bincount(face, ~same, minlength=len(top)) == 0
        if SECTOR_FLAGS in me.attributes:
            flags = _read(me, SECTOR_FLAGS)
            good &= flags[top] == flags[base[top]]
        top = top[good]

    colors = _corner_colors(me)
    mask = np.zeros(len(slot), np.int32)
    uvs = _read(me, UVMAP) if UVMAP in me.attributes else None
    raws = [n for n in (RAW_U, RAW_V) if n in me.attributes]
    for k in np.unique(level[top]).tolist():
        if uvs is not None and len(me.uv_layers) >= 8:  # Blender's limit
            top = top[level[top] < k]
            break
        mine = top[level[top] == k]
        up, below, _ = lines_up(mine)
        mask[base[mine]] |= 1 << k
        value = np.concatenate([colors[:, :3], np.zeros((len(colors), 1), np.float32)], axis=1)
        value[below] = colors[up]
        _write(me, color_name(k), value, "BYTE_COLOR", "CORNER")
        if uvs is not None:
            value = uvs.copy()
            value[below] = uvs[up]
            _write(me, uv_name(k), value, "FLOAT2", "CORNER")
        for name in raws:
            value = _read(me, name)
            value[below] = value[up]
            _write(me, f"{name}.{k}", value, "FLOAT", "CORNER")
    _write(me, PRELIT, colors, "BYTE_COLOR", "CORNER")
    me.color_attributes.active_color = me.color_attributes[PRELIT]
    _write(me, MASK, mask, "INT", "FACE")

    keep = np.ones(len(slot), bool)
    keep[top] = False
    faces = np.nonzero(keep)[0]
    kept_loops = np.repeat(keep, size)
    loops = np.nonzero(kept_loops)[0]

    # join vertices at the same place, except those of faces that would then be the same
    stacks = np.unique(_stacks(me)[faces], return_inverse=True, return_counts=True)
    alone = (stacks[2][stacks[1].reshape(-1)] > 1) | flat[faces]
    apart = np.zeros(len(me.vertices), bool)
    apart[corner[loops][np.repeat(alone, size[faces])]] = True
    co = _get(me.vertices, "co", 3, np.float32).view(np.uint32)
    own = np.where(apart, np.arange(1, len(co) + 1), 0).astype(np.uint32)
    rows = np.column_stack([co, *weights, own])
    first, which = np.unique(rows, axis=0, return_index=True, return_inverse=True)[1:]
    joined = first[which.reshape(-1)]
    verts, corners = np.unique(joined[corner[loops]], return_inverse=True)
    _rebuild(me, verts, corners.reshape(-1), loops, faces, joined)
    return len(top)


def _stacks(me):
    from .islands import face_stacks

    return face_stacks(me)


# --- split


def split(me) -> int:
    """Make the layer copies again. Returns the number of copies."""
    if MASK not in me.attributes:
        return 0
    if me.color_attributes.get(PRELIT) is None or me.color_attributes[PRELIT].domain != "CORNER":
        _write(me, PRELIT, _corner_colors(me), "BYTE_COLOR", "CORNER")
    mats = list(me.materials)
    mask = _read(me, MASK)
    slot = np.clip(_get(me.polygons, "material_index"), 0, max(len(mats) - 1, 0))
    runs = layers._runs(mats) if mats else np.zeros(1, np.int64)
    base = np.array([layer_of(m) == 0 for m in mats] or [True])
    corner = _get(me.loops, "vertex_index")
    start, size = _get(me.polygons, "loop_start"), _get(me.polygons, "loop_total")
    copies, levels = [], []
    levels_used = [k for k in range(1, 31) if color_name(k) in me.attributes]
    for k in levels_used:
        there = np.zeros(len(mats) or 1, bool)  # base slots with a layer k above
        there[: len(runs) - k] = runs[k:] == np.arange(len(runs) - k)
        f = np.nonzero((mask >> k & 1 > 0) & (base & there)[slot])[0]
        copies.append(f)
        levels.append(np.full(len(f), k))
    copies = np.concatenate(copies) if copies else np.zeros(0, np.int64)
    levels = np.concatenate(levels) if levels else np.zeros(0, np.int64)

    n = size[copies]
    face = np.repeat(np.arange(len(copies)), n)
    source = start[copies][face] + np.arange(len(face)) - np.repeat(np.cumsum(n) - n, n)
    # every layer has its own vertices
    nv, nl, nf = len(me.vertices), len(me.loops), len(me.polygons)
    to = slot[copies] + levels
    keys, corners = np.unique(to[face].astype(np.int64) * nv + corner[source], return_inverse=True)
    if len(copies):
        _rebuild(
            me,
            np.concatenate([np.arange(nv), keys % nv]),
            np.concatenate([corner, nv + corners.reshape(-1)]),
            np.concatenate([np.arange(nl), source]),
            np.concatenate([np.arange(nf), copies]),
        )
        index = np.concatenate([slot, to])
        me.polygons.foreach_set("material_index", index.astype(np.int32))
    per_corner = np.concatenate([np.zeros(nl, np.int64), levels[face]])
    pairs = [(PRELIT, color_name), (UVMAP, uv_name)]
    pairs += [(raw, lambda k, raw=raw: f"{raw}.{k}") for raw in (RAW_U, RAW_V)]
    for target, name in pairs:
        if target not in me.attributes:
            continue
        values = _read(me, target)
        for k in levels_used:
            if name(k) in me.attributes:
                mine = per_corner == k
                values[mine] = _read(me, name(k))[mine]
        _write(me, target, values)
    for name in [MASK, *(f(k) for k in levels_used for _, f in pairs)]:
        if name in me.attributes:
            me.attributes.remove(me.attributes[name])
    if UVMAP in me.uv_layers:
        me.uv_layers.active = me.uv_layers[UVMAP]
    me.color_attributes.active_color = me.color_attributes[PRELIT]
    me.update()
    return len(copies)


# --- objects


def has_copies(me) -> bool:
    """Not merged, and there may be layer copies."""
    return MASK not in me.attributes and any(layer_of(m) for m in me.materials)


def activate(obj, level: int) -> None:
    """Show the UVs of this layer in the UV editor."""
    me = obj.data
    if uv_name(level) in me.uv_layers:
        me.uv_layers.active = me.uv_layers[uv_name(level)]


def active_slot(obj) -> int:
    """Material slot of the layer being edited. A face only knows its base material, so
    in Edit Mode the active UV map tells the layer."""
    slot = obj.active_material_index
    if not is_merged(obj) or obj.mode != "EDIT":
        return slot
    slots = layers.run_slots(obj, slot)
    uv = obj.data.uv_layers.active
    for level, s in enumerate(slots):
        if uv is not None and slot == slots[0] and uv.name == uv_name(level):
            return s
    return slot


def join(obj) -> int:
    """Merge the layers of an object and show them in its materials."""
    me = obj.data
    me.pop(TEMPORARY, None)
    if obj.vertex_groups:  # they would be lost
        return 0
    count = merge(me)
    if MASK in me.attributes:
        refresh()
    return count


def open_up(obj) -> None:
    """Split a merged object for a tool that works on the copies; ``join`` ends it."""
    if is_merged(obj):
        split(obj.data)
        obj.data[TEMPORARY] = 1


def _merged_meshes():
    return [me for me in bpy.data.meshes if MASK in me.attributes]


def _runs(me):
    """(slot, base material, layer materials) of every layered material."""
    mats = list(me.materials)
    runs = layers._runs(mats).tolist() if mats else []
    for i, m in enumerate(mats):
        if m is not None and runs[i] == i and layer_of(m) == 0:
            above = [mats[j] for j in range(i + 1, len(mats)) if runs[j] == i]
            if above:
                yield i, m, above


def layers_over(mat) -> list:
    """The layers shown on top of a base material."""
    for me in _merged_meshes():
        for _, base, above in _runs(me):
            if base == mat:
                return above
    return []


def bases_under(mat) -> list:
    """The base materials that show this layer material."""
    found = [b for me in _merged_meshes() for _, b, above in _runs(me) if mat in above]
    return list(dict.fromkeys(found))


def _signature(above) -> str:
    out = []
    for m in above:
        node = m.node_tree.nodes.get(materials.TEX_NODE) if m.node_tree else None
        image = node.image.name if node is not None and node.image is not None else ""
        out.append((repr(material_fields_from_props(m.madagascar_rw)), image))
    return repr(out)


def _copies(a, b) -> bool:
    """One was copied from the other, and they are still the same."""
    return a == b or (a.madagascar_rw.blob == b.madagascar_rw.blob and layers._alike(a, b))


def refresh() -> None:
    """Every base material shows its own layers. Where one is used below different layers,
    it gets copies."""
    shown = {}
    for me in _merged_meshes():
        for slot, base, above in _runs(me):
            for other, layers_ in shown.items():
                if layers_ == above and _copies(other, base):
                    if other != base:
                        me.materials[slot] = other
                    break
            else:
                if base in shown:
                    base = base.copy()
                    me.materials[slot] = base
                shown[base] = above
    for base, above in shown.items():
        if base.madagascar_rw.is_rw and base.get(materials.OVER) != _signature(above):
            materials.rebuild_preview(base)
    for mat in bpy.data.materials:
        if materials.OVER in mat and mat not in shown:
            materials.rebuild_preview(mat)


def _repair():
    """Merge what an undo or a saved file brought back split."""
    from . import paint

    if paint.running() or bpy.context.mode != "OBJECT":
        return
    for obj in bpy.data.objects:
        if obj.type == "MESH" and TEMPORARY in obj.data:
            paint.clean(obj)
            join(obj)


@persistent
def _later(*_args):
    if any(TEMPORARY in me for me in bpy.data.meshes):
        bpy.app.timers.register(_repair, first_interval=0)


class MADAGASCAR_OT_merge_layers(bpy.types.Operator):
    """Turn the stacked copies of the ground into one mesh that is easy to edit, in all
    objects. The export makes the copies again"""

    bl_idname = "madagascar.merge_layers"
    bl_label = "Merge Layers into One Mesh"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    @classmethod
    def poll(cls, context):
        return context.mode in {"OBJECT", "EDIT_MESH"}

    def execute(self, context):
        editing = context.mode == "EDIT_MESH"
        if editing:
            bpy.ops.object.mode_set(mode="OBJECT")
        layers._show_all(context)
        count = 0
        for obj in context.scene.objects:
            if layers._render_mesh(obj) and has_copies(obj.data):
                count += join(obj)
        if editing:
            bpy.ops.object.mode_set(mode="EDIT")
        self.report({"INFO"}, f"Merged {count} stacked faces")
        return {"FINISHED"}


HANDLERS = ("undo_post", "redo_post", "load_post")


def register():
    bpy.utils.register_class(MADAGASCAR_OT_merge_layers)
    for name in HANDLERS:
        getattr(bpy.app.handlers, name).append(_later)


def unregister():
    for name in HANDLERS:
        getattr(bpy.app.handlers, name).remove(_later)
    bpy.utils.unregister_class(MADAGASCAR_OT_merge_layers)
