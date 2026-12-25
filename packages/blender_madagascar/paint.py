"""Paint a texture onto the ground, across objects and materials in one stroke.

The game fades a texture in with an extra layer of faces and vertex alpha (see layers.py).
The ground of a level is split into several BSPs and many materials, and Blender's own
vertex paint only works on one object, so this brush does it itself: it creates the layer
where it is missing and sets the vertex alpha of all objects under the brush."""

import time

import bmesh
import bpy
import gpu
import numpy as np
from bpy.app.handlers import persistent
from bpy.props import (
    BoolProperty,
    EnumProperty,
    FloatProperty,
    FloatVectorProperty,
    PointerProperty,
    StringProperty,
)
from bpy_extras import view3d_utils
from gpu_extras.batch import batch_for_shader
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import bpy_convert, detail, ground, layers, swatch, textures
from .props import _search_textures, layer_of

NEW = "madagascar_new"  # face attribute: layer faces created while painting
FACING = 0.25  # faces up to ~75 degrees from the one under the cursor are painted
LEVEL = 0.7  # a texture is ground if this share of its faces is roughly level (0.5: fence poles)
# Creating layers rebuilds the mesh (0.1 to 0.3 s for a big map), whatever the number of
# faces: do it for this many brush sizes around at once
MARGIN = 10
AHEAD = 5  # and again when the mouse rests this close to ground without the layer
REST = 0.15  # seconds the mouse has to rest until that is done ahead of a stroke


class MadagascarPaint(bpy.types.PropertyGroup):
    texture: StringProperty(
        name="Texture",
        description="Texture name in the level's TXD. Suggests the textures loaded in this file",
        search=_search_textures,
    )
    mode: EnumProperty(
        name="Mode",
        items=(
            ("SHOW", "Paint", "Fade the texture in"),
            ("HIDE", "Erase", "Fade the texture out"),
        ),
    )
    color: FloatVectorProperty(
        name="Color",
        description="Tints the texture where you paint. White: the normal look. The shadows "
        "of the ground are kept",
        subtype="COLOR_GAMMA",  # as stored in the file
        size=3,
        min=0.0,
        max=1.0,
        default=(1.0, 1.0, 1.0),
    )
    radius: FloatProperty(
        name="Size",
        description="Radius of the brush. [ and ] or Shift + mouse wheel change it too",
        subtype="DISTANCE",
        min=0.01,
        soft_max=20.0,
        default=2.0,
    )
    strength: FloatProperty(
        name="Strength",
        description="How far one stroke fades the texture",
        subtype="FACTOR",
        min=0.01,
        max=1.0,
        default=1.0,
    )
    geometry: BoolProperty(
        name="Add Geometry",
        description="Split the ground at the edge of every stroke, so that it fades out nicely "
        "on big triangles too. Happens when you release the mouse",
        default=False,
    )
    quality: EnumProperty(
        name="Detail",
        description="How finely the ground is split, compared to the size of the brush",
        items=(
            ("LOW", "Low", "Few triangles, rough edges"),
            ("MEDIUM", "Medium", "A good edge for most ground"),
            ("HIGH", "High", "Smooth edges, many triangles"),
        ),
        default="MEDIUM",
    )


# --- the brush, without any user interface


def _get(items, name, n=1, dtype=np.float32):
    out = np.empty(len(items) * n, dtype)
    items.foreach_get(name, out)
    return out.reshape(-1, n) if n > 1 else out


def _texture(mat) -> str:
    p = mat.madagascar_rw if mat is not None else None
    return p.texture_name.lower() if p is not None and p.is_rw and p.textured else ""


def _is_ground(mat) -> bool:
    """Can carry layers: a base material that is not see-through itself."""
    p = mat.madagascar_rw if mat is not None else None
    return p is not None and layer_of(mat) == 0 and not (p.is_rw and p.tfb_blend_mode)


def _distance(points, a, b):
    """Distance of points to the line from a to b."""
    ab = b - a
    n = float(ab @ ab)
    t = np.clip((points - a) @ ab / n, 0, 1)[:, None] if n > 1e-12 else 0.0
    return np.linalg.norm(points - (a + t * ab), axis=1)


def _falloff(d):
    """1 in the inner half of the brush, then smoothly down to 0 at its edge."""
    x = np.clip(2 * (1 - d), 0, 1)
    return x * x * (3 - 2 * x)


class _Surface:
    """Arrays of one object for painting one texture."""

    def __init__(self, obj, texture, hidden):
        me = obj.data
        m = np.array(obj.matrix_world, np.float64)
        mats = list(me.materials)
        self.faces = len(me.polygons)
        self.corner = _get(me.loops, "vertex_index", dtype=np.int32)
        self.start = _get(me.polygons, "loop_start", dtype=np.int32)
        size = _get(me.polygons, "loop_total", dtype=np.int32)
        self.pos = _get(me.vertices, "co", 3) @ m[:3, :3].T + m[:3, 3]
        normal = _get(me.polygons, "normal", 3) @ np.linalg.pinv(m[:3, :3])
        self.normal = normal / np.maximum(np.linalg.norm(normal, axis=1), 1e-12)[:, None]

        edit = layers._Layers(me)
        slot = edit.slot
        table = np.array([[_is_ground(t), _texture(t) == texture.lower()] for t in mats], bool)
        ground, same = table[slot].T
        if hidden:
            ground = ground & ~_get(me.polygons, "hide", dtype=bool)
        level = edit.levels()
        ids, which = np.unique(edit.groups(), return_inverse=True)
        which = which.reshape(-1)

        def any_in_stack(mask):
            return np.bincount(which[mask], minlength=len(ids))[which] > 0

        height = np.zeros(len(ids), np.int64)
        np.maximum.at(height, which, level + 1)
        self.is_layer = (level > 0) & same & any_in_stack(ground)
        # nothing to blend where the ground has this texture itself
        lacks = ground & ~same & ~any_in_stack(self.is_layer)
        self.open = lacks & (height[which] < layers.MAX_LAYERS)
        self.full = lacks & ~self.open
        # texture of the ground below each face
        base = layers._runs(mats)
        self.below, self.texture = np.unique([_texture(mats[i]) for i in base], return_inverse=True)
        self.texture = self.texture.reshape(-1)[slot]
        self.layer_slots = np.unique(slot[self.is_layer]).tolist()

        # the values to paint: one per vertex or face corner, as the colours are stored
        attr = me.color_attributes.get(bpy_convert.PRELIT)
        loops = np.nonzero(np.repeat(self.is_layer, size))[0]
        self.row = loops
        if attr is None or attr.domain == "POINT":
            self.row = self.corner[loops]
        self.rows = len(me.vertices) if attr is None or attr.domain == "POINT" else len(me.loops)
        self.row_pos = self.pos[self.corner[loops]]
        face = np.repeat(np.arange(self.faces), size)
        self.loop_face = face
        self.row_face = face[loops]

        # colour of the ground below: its light and shadow
        self.light = np.ones((len(loops), 3), np.float32)
        below = np.nonzero((ground & any_in_stack(self.is_layer))[face])[0]
        if attr is not None and len(below):
            values = bpy_convert._color_values(attr)
            colors = values[self.corner[below] if attr.domain == "POINT" else below, :3]
            # the same corner of the same stack; the coordinates only have to differ in it
            spots = np.round(_get(me.vertices, "co", 3), 2) + 0.0
            spots = np.unique(spots, axis=0, return_inverse=True)[1].reshape(-1).astype(np.int64)

            def key(at):
                return which[face[at]].astype(np.int64) * len(spots) + spots[self.corner[at]]

            keys, first = np.unique(key(below), return_index=True)
            mine = key(loops)
            at = np.minimum(np.searchsorted(keys, mine), len(keys) - 1)
            found = keys[at] == mine
            self.light[found] = colors[first[at[found]]]

    def paintable(self, normals, textures):
        """Faces the brush may paint, seen from ground with one of these normals."""
        allowed = np.isin(self.below, list(textures))[self.texture]
        normals = np.atleast_2d(normals)
        return allowed & (np.abs(self.normal @ normals.T) > FACING).any(axis=1)

    def touched(self, dabs, radius):
        """Faces with a vertex in the brush."""
        near = np.zeros(len(self.pos), bool)
        box = _in_box(self.pos, dabs, radius)
        for a, b, _ in dabs:
            near[box] |= _distance(self.pos[box], a, b) < radius
        if not near.any():
            return np.zeros(self.faces, bool)
        return np.logical_or.reduceat(near[self.corner], self.start)

    def spread(self, values, rows) -> None:
        """Tint the invisible points next to painted ones like their visible neighbours.
        Colours are blended over a face: the edge would fade into the untinted texture."""

        def around(picked):
            """The corners of all layer faces that have one of these points."""
            mark = np.zeros(len(values), bool)
            mark[picked] = True
            faces = np.zeros(self.faces, bool)
            faces[self.row_face[mark[self.row]]] = True
            return np.nonzero(faces[self.row_face])[0]

        hidden = np.unique(self.row[around(rows)])
        hidden = hidden[values[hidden, 3] < 0.5 / 255]
        if not len(hidden):
            return
        at = around(hidden)
        row, face, light = self.row[at], self.row_face[at], np.maximum(self.light[at], 1 / 255)
        alpha = np.where(values[row, 3] < 0.5 / 255, 0.0, values[row, 3])
        tint = np.minimum(values[row, :3] / light, 2.0)
        columns = np.column_stack([tint * alpha[:, None], alpha])
        for index, size in ((face, self.faces), (row, len(values))):  # per face, then per point
            total = [np.bincount(index, c, minlength=size)[index] for c in columns.T]
            columns = np.column_stack(total)
        use = (alpha == 0) & (columns[:, 3] > 0)
        values[row[use], :3] = np.minimum(columns[use, :3] / columns[use, 3:] * light[use], 1.0)


def _bounds(dabs, radius):
    ends = np.array([(a, b) for a, b, _ in dabs]).reshape(-1, 3)
    return ends.min(axis=0) - radius, ends.max(axis=0) + radius


def _in_box(points, dabs, radius):
    lo, hi = _bounds(dabs, radius)
    x = np.nonzero((points[:, 0] >= lo[0]) & (points[:, 0] <= hi[0]))[0]
    return x[((points[x] >= lo) & (points[x] <= hi)).all(axis=1)]


def _empty(me):
    """Layer faces that were created for painting and that nothing was painted on."""
    mark = me.attributes.get(NEW)
    attr = me.color_attributes.get(bpy_convert.PRELIT)
    if mark is None or attr is None or not len(me.polygons):
        return np.zeros(len(me.polygons), bool)
    new = _get(mark.data, "value", dtype=np.int32) > 0
    alpha = bpy_convert._color_values(attr)[:, 3]
    if attr.domain == "POINT":
        alpha = alpha[_get(me.loops, "vertex_index", dtype=np.int32)]
    seen = np.maximum.reduceat(alpha, _get(me.polygons, "loop_start", dtype=np.int32))
    return new & (seen < 0.5 / 255)


def _drawn(me) -> int:
    """Triangles the game will draw."""
    return int((_get(me.polygons, "loop_total", dtype=np.int32) - 2)[~_empty(me)].sum())


def clean(obj, created=()) -> None:
    """Remove the layer faces that were created for painting and stayed empty."""
    me = obj.data
    if me.attributes.get(NEW) is None:
        return
    empty = _empty(me)
    me.attributes.remove(me.attributes[NEW])
    if empty.any():
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        doomed = [bm.faces[i] for i in np.nonzero(empty)[0].tolist()]
        bmesh.ops.delete(bm, geom=doomed, context="FACES")
        bm.to_mesh(me)
        bm.free()
        me.update()
    layers.drop_unused(obj, created)


class Painter:
    def __init__(self, context, texture: str, like=None):
        """``like``: layer material whose settings new layers get."""
        self.texture = texture
        self.like = like.name if like is not None else None
        self.isolated = context.scene.madagascar_islands.active >= 0
        self.objects = []  # by name: undo replaces the objects
        self.surfaces = {}
        self.stroke = None
        self.created = set()  # names of materials
        self.full = self.missed = False
        self._build_tree(context)

    def _build_tree(self, context):
        verts, tris, below, first, seen = [], [], [], 0, set()
        area = {}  # texture -> [all, level]
        for obj in context.view_layer.objects:
            if not layers._render_mesh(obj) or not obj.visible_get() or obj.data in seen:
                continue
            p, me = obj.madagascar_bsp, obj.data
            if (p.is_bsp and p.variant == "Sky") or not len(me.polygons) or not len(me.materials):
                continue
            seen.add(me)
            clean(obj)  # left over after an undo
            ground = np.array([_is_ground(m) for m in me.materials], bool)
            slot = np.clip(_get(me.polygons, "material_index", dtype=np.int32), 0, len(ground) - 1)
            use = ground[slot]
            if self.isolated:
                use &= ~_get(me.polygons, "hide", dtype=bool)
            if not use.any():
                continue
            names = [_texture(m) for m in me.materials]
            me.calc_loop_triangles()
            tri = _get(me.loop_triangles, "vertices", 3, np.int32)
            face = _get(me.loop_triangles, "polygon_index", dtype=np.int32)
            tri, face = tri[use[face]], face[use[face]]
            m = np.array(obj.matrix_world, np.float64)
            pos = _get(me.vertices, "co", 3) @ m[:3, :3].T + m[:3, 3]
            self.objects.append((obj.name, pos.min(0), pos.max(0)))
            verts.append(pos)
            tris.append(tri + first)
            below += [names[i] for i in slot[face].tolist()]
            a, b, c = pos[tri].transpose(1, 0, 2)
            cross = np.cross(b - a, c - a)
            size = np.linalg.norm(cross, axis=1)
            flat = np.abs(cross[:, 2]) > size / 2
            for i in np.unique(slot[face]).tolist():
                total = area.setdefault(names[i], [0.0, 0.0])
                mine = slot[face] == i
                total[0] += size[mine].sum()
                total[1] += size[mine & flat].sum()
            first += len(pos)
        self.ground = {t for t, (total, flat) in area.items() if flat > LEVEL * total}
        self.below = below
        self.tree = None
        if verts:
            self.tree = BVHTree.FromPolygons(
                np.concatenate(verts).tolist(), np.concatenate(tris).tolist(), all_triangles=True
            )

    def hit(self, origin, direction):
        """(position, normal, texture) of the ground on a ray, or None."""
        if self.tree is None:
            return None
        pos, normal, index, _ = self.tree.ray_cast(origin, direction)
        return None if pos is None else (np.array(pos), np.array(normal), self.below[index])

    def reset(self):
        """Forget what is known about the meshes, for example after an undo."""
        self.surfaces.clear()
        self.stroke = None

    def _surface(self, name):
        surface = self.surfaces.get(name)
        if surface is None:
            obj = bpy.data.objects[name]
            ground.open_up(obj)
            surface = _Surface(obj, self.texture, self.isolated)
            if surface.layer_slots and layers._own_vertices(obj.data, surface.layer_slots):
                surface = _Surface(obj, self.texture, self.isolated)
            self.surfaces[name] = surface
        return surface

    def begin(
        self,
        show: bool,
        radius: float,
        strength: float,
        texture: str | None = None,
        color=(1.0, 1.0, 1.0),
    ):
        """Start a stroke. It paints all ground, and also ``texture``: the one it starts on."""
        self.stroke = {"show": show, "radius": radius, "strength": strength}
        self.stroke["color"] = np.array(color, np.float32)
        self.stroke |= {"dabs": [], "values": {}, "old": {}, "weight": {}}
        self.stroke["on"] = {t for t in (*self.ground, texture) if t is not None}
        self.full = self.missed = False

    def dab(self, a, b, normal):
        """Move the brush from a to b, on ground with this normal."""
        self.dabs([(a, b, normal)])

    def dabs(self, dabs):
        s, radius = self.stroke, self.stroke["radius"]
        dabs = [tuple(np.asarray(v, np.float64) for v in d) for d in dabs]
        s["dabs"] += dabs
        touched = {}
        lacking = False
        for name in self._near(dabs, radius):
            surface = self._surface(name)
            faces = surface.touched(dabs, radius)
            faces &= surface.paintable([d[2] for d in dabs], s["on"])
            if faces.any():
                touched[name] = dabs
                self.full |= s["show"] and bool((faces & surface.full).any())
                lacking |= bool((faces & surface.open).any())
        if lacking and s["show"]:
            for name in self._add_layers(dabs, radius, s["on"]):
                touched[name] = s["dabs"]  # what was missed because the layer was missing
        for name, todo in touched.items():
            self._apply(name, todo)
        self.missed = not touched

    def _near(self, dabs, radius):
        lo, hi = _bounds(dabs, radius)
        return [n for n, low, high in self.objects if (lo <= high).all() and (hi >= low).all()]

    def prepare(self, pos, normal, texture, radius):
        """Create the layers around a place ahead of a stroke, if they are missing."""
        dabs, textures = [(pos, pos, normal)], {*self.ground, texture}
        for name in self._near(dabs, radius * AHEAD):
            surface = self._surface(name)
            faces = surface.touched(dabs, radius * AHEAD) & surface.open
            if (faces & surface.paintable(normal, textures)).any():
                self._add_layers(dabs, radius, textures)
                return

    def _add_layers(self, dabs, radius, textures):
        """In all objects around the brush. Returns the objects changed."""
        return [
            name
            for name in self._near(dabs, radius * MARGIN)
            if self._add_layer(name, dabs, radius * MARGIN, textures)
        ]

    def _add_layer(self, name, dabs, radius, textures) -> bool:
        obj = bpy.data.objects[name]
        me, surface = obj.data, self._surface(name)
        faces = surface.open & np.isin(surface.below, list(textures))[surface.texture]
        if faces.any():
            faces &= surface.touched(dabs, radius)
        if not faces.any():
            return False
        if not ground.has_copies(me):  # its first layer: merge it like the others
            me[ground.TEMPORARY] = 1
        active, before = obj.active_material, set(bpy.data.materials.keys())
        like = bpy.data.materials.get(self.like) if self.like else None
        layers.add_layer(obj, faces, self.texture, 0.0, like)
        self.created |= set(bpy.data.materials.keys()) - before
        if active is not None:
            obj.active_material_index = max(me.materials.find(active.name), 0)
        mark = me.attributes.get(NEW) or me.attributes.new(NEW, "INT", "FACE")
        new = _get(mark.data, "value", dtype=np.int32)
        new[surface.faces :] = 1
        mark.data.foreach_set("value", new)
        self.surfaces[name] = _Surface(obj, self.texture, self.isolated)
        if self.stroke is not None:
            self.stroke["values"].pop(name, None)
        return True

    def _apply(self, name, dabs):
        s, surface = self.stroke, self.surfaces[name]
        if not len(surface.row):
            return
        me = bpy.data.objects[name].data
        attr = me.color_attributes.get(bpy_convert.PRELIT)
        if attr is None:
            return
        values = s["values"].get(name)
        if values is None:
            values = s["values"][name] = bpy_convert._color_values(attr)
            old = s["old"].get(name)
            if old is None:
                s["old"][name], s["weight"][name] = values.copy(), np.zeros(len(values))
            elif len(old) < len(values):  # faces were added: they come after the old ones
                s["old"][name] = np.concatenate([old, values[len(old) :]])
                more = np.zeros(len(values) - len(old))
                s["weight"][name] = np.concatenate([s["weight"][name], more])
        old, weight = s["old"][name], s["weight"][name]
        box = _in_box(surface.row_pos, dabs, s["radius"])
        if not len(box):
            return
        pos, rows, face = surface.row_pos[box], surface.row[box], surface.row_face[box]
        allowed = np.isin(surface.below, list(s["on"]))[surface.texture[face]]
        normals = surface.normal[face]
        for a, b, normal in dabs:
            use = allowed & (np.abs(normals @ normal) > FACING)
            w = _falloff(_distance(pos[use], a, b) / s["radius"]) * s["strength"]
            np.maximum.at(weight, rows[use], w)
        rows, first = np.unique(rows, return_index=True)
        w, before = weight[rows], old[rows]
        alpha = before[:, 3]
        if s["show"]:
            alpha = alpha + (1 - alpha) * w
            # where nothing was visible yet, the colour is the new one at once
            mix = np.divide(w, alpha, out=np.zeros(len(w)), where=alpha > 0)[:, None]
            tint = surface.light[box][first] * s["color"]
            values[rows, :3] = before[:, :3] + (tint - before[:, :3]) * mix
        else:
            alpha = alpha * (1 - w)
        values[rows, 3] = alpha
        if s["show"]:
            surface.spread(values, rows)
        attr.data.foreach_set("color_srgb", values.ravel())
        me.update()

    def refine(self, quality: str) -> int:
        """Before the end of a stroke: add the triangles it needs and paint it again.
        Returns how many triangles more the game has to draw."""
        s = self.stroke
        if s is None or not s["dabs"]:
            return 0
        s["quality"] = quality
        names = self._near(s["dabs"], s["radius"])
        normals = [d[2] for d in s["dabs"]]
        objects, before = [], 0
        for name in names:
            surface = self._surface(name)
            me = bpy.data.objects[name].data
            alpha, change = np.zeros(len(me.loops)), np.zeros(len(me.loops))
            attr = me.color_attributes.get(bpy_convert.PRELIT)
            if attr is not None:  # as it was before the stroke
                values, old = bpy_convert._color_values(attr), s["old"].get(name)
                if old is not None:
                    values[: len(old)] = old
                    attr.data.foreach_set("color_srgb", values.ravel())
                loops = np.nonzero(surface.is_layer[surface.loop_face])[0]
                mine = values[surface.row]
                alpha[loops] = mine[:, 3]
                change[loops] = np.abs(mine[:, :3] - surface.light * s["color"]).max(axis=1)
            before += _drawn(me)
            look = surface.is_layer | (surface.open if s["show"] else False)
            look = look & surface.paintable(normals, s["on"])
            objects.append((me, surface.pos, look, alpha, change))
        for i in detail.refine(objects, s) if objects else []:
            self.surfaces.pop(names[i], None)
            for part in ("old", "weight"):
                s[part].pop(names[i], None)
        s["values"].clear()
        dabs, s["dabs"] = s["dabs"], []
        self.dabs(dabs)
        return sum(_drawn(bpy.data.objects[n].data) for n in names) - before

    def end(self) -> bool:
        """End the stroke. True if it changed something."""
        changed = self.stroke is not None and any(w.any() for w in self.stroke["weight"].values())
        self.stroke = None
        return changed

    def finish(self):
        """Remove new layer faces that nothing was painted on."""
        self.reset()
        for name, _, _ in self.objects:
            obj = bpy.data.objects.get(name)
            if obj is not None:
                clean(obj, self.created)
                if ground.TEMPORARY in obj.data:
                    ground.join(obj)
        for name in self.created:
            mat = bpy.data.materials.get(name)
            if mat is not None and not mat.users:
                bpy.data.materials.remove(mat)


# --- the tool in the 3D view

_active = None  # the running operator


def running() -> bool:
    return _active is not None


def stroking() -> bool:
    return _active is not None and _active.painting


@persistent
def _after_undo(*_args):
    if _active is not None:
        _active.painter.reset()


def clean_all(context) -> None:
    """Before an export: no layer faces without anything painted on them."""
    for obj in context.scene.objects:
        if obj.type == "MESH" and obj.data.attributes.get(NEW) is not None:
            clean(obj)
    if _active is not None:
        _active.painter.reset()


def _redraw():
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                area.tag_redraw()


NAVIGATION = {
    "MIDDLEMOUSE", "WHEELUPMOUSE", "WHEELDOWNMOUSE", "WHEELINMOUSE", "WHEELOUTMOUSE",
    "TRACKPADPAN", "TRACKPADZOOM", "MOUSEROTATE", "MOUSESMARTZOOM", "HOME",
}  # fmt: skip


class MADAGASCAR_OT_paint_texture(bpy.types.Operator):
    """Paint this texture onto the ground, over all maps and materials.
    Where the ground has no layer for it yet, one is added"""

    bl_idname = "madagascar.paint_texture"
    bl_label = "Paint Texture"

    texture: StringProperty(options={"HIDDEN", "SKIP_SAVE"})

    @classmethod
    def poll(cls, context):
        return (
            _active is None
            and context.mode in {"OBJECT", "EDIT_MESH"}
            and context.area is not None
            and context.area.type == "VIEW_3D"
        )

    def invoke(self, context, event):
        global _active
        settings = context.scene.madagascar_paint
        if self.texture:
            settings.texture = self.texture
        if not settings.texture:
            self.report({"ERROR"}, "Choose the texture to paint")
            return {"CANCELLED"}
        if context.mode == "EDIT_MESH":
            bpy.ops.object.mode_set(mode="OBJECT")
        layers._show_all(context)
        like = _like(context, settings.texture)
        context.window.cursor_set("WAIT")
        self.painter = Painter(context, settings.texture, like)
        context.window.cursor_set("DEFAULT")
        if self.painter.tree is None:
            self.report({"ERROR"}, "There is no visible ground to paint on")
            return {"CANCELLED"}
        shading = context.space_data.shading
        if shading.type in {"SOLID", "WIREFRAME"}:
            shading.type = "MATERIAL"  # the others show no textures
        self.spot = self.last = self.mouse = None
        self.painting = self.done = self.painted = False
        self.added = None  # triangles of the last stroke
        self.area = context.area
        self.handle = bpy.types.SpaceView3D.draw_handler_add(self.draw_ring, (), "WINDOW", "POST_VIEW")
        self.moved = time.perf_counter()
        self.timer = context.window_manager.event_timer_add(0.1, window=context.window)
        self.workspace = context.workspace
        self.workspace.status_text_set(
            "Left mouse: paint    Ctrl: the opposite    [ ] or Shift + wheel: size    Esc: done"
        )
        _active = self
        context.window_manager.modal_handler_add(self)
        _redraw()
        return {"RUNNING_MODAL"}

    def close(self):
        global _active
        if _active is not self:
            return
        _active = None
        bpy.types.SpaceView3D.draw_handler_remove(self.handle, "WINDOW")
        self.workspace.status_text_set(None)
        bpy.context.window_manager.event_timer_remove(self.timer)
        _redraw()

    def cancel(self, context):
        self.close()

    def modal(self, context, event):
        if context.mode != "OBJECT" or context.area is None:
            self.close()
            return {"CANCELLED"}
        if self.done:
            return self.finish(context)
        if self.painting:
            # the moves in between only cost time: move() fills the gaps itself
            if event.type == "MOUSEMOVE":
                self.move(context, event)
            elif event.type == "LEFTMOUSE" and event.value == "RELEASE":
                self.end_stroke()
            return {"RUNNING_MODAL"}

        where = self.region(event)
        if where is None:
            self.spot = None
            self.area.tag_redraw()
            return {"PASS_THROUGH"}
        settings = context.scene.madagascar_paint
        if event.type == "TIMER":
            if self.spot and self.moved and time.perf_counter() - self.moved > REST:
                self.moved = None  # once per rest
                if settings.mode == "SHOW":
                    self.painter.prepare(*self.spot, settings.radius)
                    self.area.tag_redraw()
            return {"PASS_THROUGH"}
        press = event.value == "PRESS"
        step = {"LEFT_BRACKET": 1 / 1.2, "RIGHT_BRACKET": 1.2}.get(event.type)
        if event.shift and event.type in {"WHEELUPMOUSE", "WHEELDOWNMOUSE"}:
            step = 1.2 if event.type == "WHEELUPMOUSE" else 1 / 1.2
        if step is not None:
            if press:
                settings.radius *= step
                _redraw()
            return {"RUNNING_MODAL"}
        other = event.type.startswith(("NUMPAD_", "NDOF_"))
        if event.type in NAVIGATION or (other and event.type != "NUMPAD_ENTER"):
            return {"PASS_THROUGH"}
        if event.type == "INBETWEEN_MOUSEMOVE":
            return {"PASS_THROUGH"}
        if event.type == "MOUSEMOVE":
            self.moved = time.perf_counter()
            self.spot = self.look(where, event)
            self.area.tag_redraw()
            return {"PASS_THROUGH"}
        if event.type == "LEFTMOUSE":
            if event.alt:
                return {"PASS_THROUGH"}
            if press:
                spot = self.look(where, event)
                self.painter.begin(
                    (settings.mode == "SHOW") != event.ctrl,
                    settings.radius,
                    settings.strength,
                    spot[2] if spot else None,
                    settings.color,
                )
                self.painting, self.last, self.mouse = True, None, None
                self.move(context, event)
            return {"RUNNING_MODAL"}
        if event.type in {"ESC", "RET", "NUMPAD_ENTER", "RIGHTMOUSE"}:
            return self.finish(context) if press else {"RUNNING_MODAL"}
        if event.type == "Z" or (event.ctrl and event.type in {"Y", "S"}):
            return {"PASS_THROUGH"}  # undo, shading, save
        return {"RUNNING_MODAL"}  # no accidental grab or delete

    def region(self, event):
        """The 3D view region if the mouse is over it, and not over a panel."""
        found = None
        for region in self.area.regions:
            x, y = event.mouse_x - region.x, event.mouse_y - region.y
            if 0 <= x < region.width and 0 <= y < region.height and region.width > 1:
                if region.type != "WINDOW":
                    return None
                found = region
        return found

    def look(self, region, event=None, mouse=None):
        r3d = self.area.spaces.active.region_3d
        if mouse is None:
            mouse = (event.mouse_x - region.x, event.mouse_y - region.y)
        origin = view3d_utils.region_2d_to_origin_3d(region, r3d, mouse)
        direction = view3d_utils.region_2d_to_vector_3d(region, r3d, mouse)
        return self.painter.hit(origin, direction)

    def move(self, context, event):
        region = next(r for r in self.area.regions if r.type == "WINDOW")
        mouse = np.array([event.mouse_x - region.x, event.mouse_y - region.y], np.float64)
        start = self.mouse if self.mouse is not None else mouse
        steps = int(np.clip(np.abs(mouse - start).max() / 12, 1, 12))
        radius = self.painter.stroke["radius"]
        self.mouse = mouse
        dabs = []
        for i in range(1, steps + 1):
            self.spot = self.look(region, mouse=tuple(start + (mouse - start) * i / steps))
            if self.spot is None:
                self.last = None
                continue
            pos, normal, _ = self.spot
            near = self.last is not None and np.linalg.norm(pos - self.last) < 4 * radius
            dabs.append((self.last if near else pos, pos, normal))
            self.last = pos
        if dabs:
            self.painter.dabs(dabs)
        self.area.tag_redraw()

    def end_stroke(self):
        self.painting = False
        painter = self.painter
        self.moved = time.perf_counter()
        settings = bpy.context.scene.madagascar_paint
        if settings.geometry and painter.stroke is not None:
            bpy.context.window.cursor_set("WAIT")
            self.added = painter.refine(settings.quality)
            bpy.context.window.cursor_set("DEFAULT")
            _redraw()
        full, missed = painter.full, painter.missed
        if painter.end():
            self.painted = True
            bpy.ops.ed.undo_push(message="Paint Texture")
        if full:
            text = f"Some faces have {layers.MAX_LAYERS} layers already, the most possible"
            self.report({"WARNING"}, text)
        elif missed:
            self.report(
                {"WARNING"}, "No vertices under the brush: make it bigger or turn on Add Geometry"
            )

    def finish(self, context):
        self.painter.finish()
        self.close()
        if self.painted:
            bpy.ops.ed.undo_push(message="Paint Texture")
        return {"FINISHED"}

    def draw_ring(self):
        context = bpy.context
        if self.spot is None or context.area != self.area:
            return
        pos, normal, _ = self.spot
        n = Vector(normal)
        side = n.orthogonal().normalized()
        up = n.cross(side)
        radius = context.scene.madagascar_paint.radius
        angle = np.linspace(0, 2 * np.pi, 49)
        shader = gpu.shader.from_builtin("UNIFORM_COLOR")
        gpu.state.blend_set("ALPHA")
        for size, alpha in ((radius, 1.0), (radius / 2, 0.4)):
            ring = pos + size * (np.outer(np.cos(angle), side) + np.outer(np.sin(angle), up))
            batch = batch_for_shader(shader, "LINE_STRIP", {"pos": ring.astype(np.float32).tolist()})
            for width, shade in ((3.0, 0.0), (1.0, 1.0)):
                gpu.state.line_width_set(width)
                shader.bind()
                shader.uniform_float("color", (shade, shade, shade, alpha))
                batch.draw(shader)
        gpu.state.line_width_set(1.0)
        gpu.state.blend_set("NONE")


class MADAGASCAR_OT_paint_done(bpy.types.Operator):
    """Stop painting"""

    bl_idname = "madagascar.paint_done"
    bl_label = "Done"

    @classmethod
    def poll(cls, context):
        return _active is not None

    def execute(self, context):
        _active.done = True  # it ends with the next event
        return {"FINISHED"}


def _like(context, texture: str):
    """The active layer, if it has this texture: new layers get its settings."""
    mat = context.object.active_material if context.object is not None else None
    return mat if layer_of(mat) and _texture(mat) == texture.lower() else None


def _draw_swatch(row, context) -> None:
    """The texture as it will look: tinted, and moving if the layer does."""
    settings = context.scene.madagascar_paint
    image = textures._existing(settings.texture) if settings.texture else None
    if _active is not None:
        like = bpy.data.materials.get(_active.painter.like or "")
    else:
        like = _like(context, settings.texture)
    p = like.madagascar_rw if like is not None else None
    base = p.color_picker[:3] if p is not None else (1.0, 1.0, 1.0)
    tint = [a * b for a, b in zip(base, settings.color, strict=True)]
    side = row.column()
    side.ui_units_x = 4
    swatch.draw(side, "brush", image, tint, p.tfb_uv_anim if p is not None and p.motion else None, 4.0)


def draw_brush(layout, context):
    """The brush in the Texture Layers panel."""
    settings = context.scene.madagascar_paint
    row = layout.row()
    _draw_swatch(row, context)
    col = row.column(align=True)
    if not running():
        col.prop(settings, "texture", text="", icon="TEXTURE")
        col.prop(settings, "color", text="")
        row = col.row(align=True)
        row.scale_y = 1.3
        row.operator(MADAGASCAR_OT_paint_texture.bl_idname, icon="BRUSH_DATA")
        return
    col.label(text=settings.texture, icon="BRUSH_DATA")
    col.row(align=True).prop(settings, "mode", expand=True)
    col.prop(settings, "color", text="")
    col.prop(settings, "radius")
    col.prop(settings, "strength")
    col.prop(settings, "geometry", toggle=True, icon="MOD_TRIANGULATE")
    if settings.geometry:
        col.row(align=True).prop(settings, "quality", expand=True)
        if _active.added is not None:
            col.label(text=f"Last stroke: {_active.added:+,} triangles")
    col.operator(MADAGASCAR_OT_paint_done.bl_idname, icon="CHECKMARK")


classes = (MadagascarPaint, MADAGASCAR_OT_paint_texture, MADAGASCAR_OT_paint_done)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.madagascar_paint = PointerProperty(type=MadagascarPaint)
    bpy.app.handlers.undo_post.append(_after_undo)
    bpy.app.handlers.redo_post.append(_after_undo)


def unregister():
    if _active is not None:
        _active.close()
    bpy.app.handlers.redo_post.remove(_after_undo)
    bpy.app.handlers.undo_post.remove(_after_undo)
    del bpy.types.Scene.madagascar_paint
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
