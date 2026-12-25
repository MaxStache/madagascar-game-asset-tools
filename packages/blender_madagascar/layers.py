"""Texture layers: a layered material like the original level exporter wrote it.

One layered material is a run of neighbouring material slots: the base, then its
blended layers. Every layer has its own exact copy of the faces, with its own UVs,
faded by vertex alpha. The layer number is stored in the material (TFB byte 0x2D8).
In all shipped levels a layer directly follows the one below it and the base is drawn
first. The operators here keep to that. Shipped levels have at most three, but Game.exe
only checks whether the number is 0 (0x444958), so more are allowed here."""

import bmesh
import bpy
import numpy as np
from bpy.props import FloatProperty, IntProperty, StringProperty

from . import bpy_convert, ground, islands, materials, paint, textures, ui
from .props import _search_textures, layer_of, material_fields_from_props

MAX_LAYERS = 8  # our own limit: every layer draws the ground once more
NAMES = ("Base", "2nd", "3rd", *(f"{n}th" for n in range(4, MAX_LAYERS + 1)))


# --- layered materials = runs of slots


def _runs(mats) -> np.ndarray:
    """First slot of the layered material each slot belongs to."""
    out = []
    for i, m in enumerate(mats):
        level = layer_of(m)
        follows = i > 0 and level > 0 and level == layer_of(mats[i - 1]) + 1
        out.append(out[-1] if follows else i)
    return np.array(out, np.int64)


def run_slots(obj, slot: int) -> list[int]:
    """Slots of the layered material that ``slot`` is part of, base first."""
    mats = [s.material for s in obj.material_slots]
    if not 0 <= slot < len(mats):
        return []
    runs = _runs(mats)
    return np.nonzero(runs == runs[slot])[0].tolist()


class _Layers:
    """Edits the slots and face materials of one mesh (Object Mode)."""

    def __init__(self, me):
        self.me = me
        self.mats = list(me.materials)
        self.slot = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get("material_index", self.slot)
        self.slot = np.clip(self.slot, 0, max(len(self.mats) - 1, 0))
        self.new = []  # [faces to copy, slot of the copy]
        self.stack = islands.face_stacks(me)

    def groups(self):
        """Per face: ID of its stack within its layered material."""
        return self.stack * max(len(self.mats), 1) + _runs(self.mats)[self.slot]

    def members(self, picked):
        """Extend a face selection to all layers of the same layered material."""
        g = self.groups()
        return np.isin(g, np.unique(g[picked]))

    def levels(self):
        return np.array([layer_of(m) for m in self.mats])[self.slot]

    def insert(self, at: int, mat) -> None:
        self.mats.insert(at, mat)
        self.slot[self.slot >= at] += 1
        for entry in self.new:
            entry[1] += entry[1] >= at

    def split(self, faces, slots) -> list[int]:
        """Give these faces their own copy of the slots; returns the new slots."""
        old = self.slot.copy()
        out = []
        for s in slots:
            out.append(len(self.mats))
            self.mats.append(self.mats[s].copy() if self.mats[s] else None)
            self.slot[faces & (old == s)] = out[-1]
        return out

    def find(self, slots, texture: str) -> list[int]:
        """Slots of a layered material that is the same as these, with this texture on top."""
        run = _runs(self.mats)
        for first in np.unique(run).tolist():
            other = np.nonzero(run == first)[0].tolist()
            if (
                len(other) > len(slots)
                and self.mats[other[len(slots)]].madagascar_rw.texture_name.lower() == texture.lower()
                and all(
                    _alike(self.mats[a], self.mats[b]) for a, b in zip(slots, other, strict=False)
                )
            ):
                return other
        return []

    def write(self) -> None:
        self.me.materials.clear()
        for m in self.mats:
            self.me.materials.append(m)
        self.me.polygons.foreach_set("material_index", self.slot.astype(np.int32))


def _alike(a, b) -> bool:
    """Same settings, for example because one was split off the other."""
    if a is None or b is None:
        return a is b
    return a == b or (
        a.madagascar_rw.is_rw
        and b.madagascar_rw.is_rw
        and repr(material_fields_from_props(a.madagascar_rw))
        == repr(material_fields_from_props(b.madagascar_rw))
    )


def _layer_material(base, level: int, texture: str, like=None):
    """A new blended layer with the settings the game's own layers have, or those of ``like``."""
    if like is not None:
        mat = like.copy()
        mat.madagascar_rw.tfb_unknown_2d8 = level
        return mat
    mat = bpy.data.materials.new(texture or "Layer")
    p = mat.madagascar_rw
    p.color = base.madagascar_rw.color if base.madagascar_rw.is_rw else (255, 255, 255, 255)
    p.color[3] = 255
    p.specular = 0.0
    p.textured, p.texture_name = True, texture
    p.has_tfb = True
    p.tfb_blend_mode = materials.BLEND_ALPHA
    p.tfb_alpha_func, p.tfb_alpha_ref = materials.ALPHA_FUNC_GREATER, 2
    p.tfb_unknown_2d8 = level
    p.is_layer = True
    p.is_rw = True
    materials.build_nodes(mat, textures.get_image(texture, None) if texture else None)
    return mat


def add_layer(obj, picked, texture: str, opacity: float, like=None) -> tuple[int, int]:
    """Put a new layer on the picked faces. Returns (faces added, faces that are full)."""
    me = obj.data
    edit = _Layers(me)
    member = edit.members(picked)
    group = edit.groups()
    level = edit.levels()
    # layers each stack has already
    ids, which = np.unique(group, return_inverse=True)
    height = np.zeros(len(ids), np.int64)
    np.maximum.at(height, which.reshape(-1), level + 1)
    height = height[which.reshape(-1)]

    full = int((member & (level == 0) & (height >= MAX_LAYERS)).sum())
    todo = member & (height < MAX_LAYERS)
    base_of = {}  # (run, height) -> faces; the run is named by its base material's slot
    runs = _runs(edit.mats)[edit.slot]
    for key in {(int(r), int(h)) for r, h in zip(runs[todo], height[todo], strict=True)}:
        base_of[key] = todo & (runs == key[0]) & (height == key[1])
    for (_, h), faces in sorted(base_of.items(), reverse=True):  # later slots first
        copy = faces & (level == 0)
        if not copy.any():
            continue
        base = int(edit.slot[copy][0])
        run = _runs(edit.mats)
        slots = np.nonzero(run == run[base])[0].tolist()
        if len(slots) > h:
            same = edit.mats[slots[h]].madagascar_rw.texture_name.lower() == texture.lower()
            if same:  # other faces of this material have that layer: extend it
                edit.new.append([copy, slots[h]])
                continue
            twin = edit.find(slots[:h], texture)
            if twin:  # these faces join others that were split off for this texture
                old = edit.slot.copy()
                for a, b in zip(slots[:h], twin, strict=False):
                    edit.slot[faces & (old == a)] = b
                edit.new.append([copy, twin[h]])
                continue
            slots = edit.split(faces, slots[:h])
        edit.insert(slots[-1] + 1, _layer_material(edit.mats[slots[0]], h, texture, like))
        edit.new.append([copy, slots[-1] + 1])
    if not edit.new:
        return 0, full
    edit.write()
    if me.color_attributes.get(bpy_convert.PRELIT) is None:
        bpy_convert.set_vertex_colors(me)

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    sources = [([bm.faces[i] for i in np.nonzero(f)[0].tolist()], s) for f, s in edit.new]
    for elem in (*bm.verts, *bm.edges, *bm.faces):
        elem.select = False
    on_verts = bm.verts.layers.color.get(bpy_convert.PRELIT)
    on_loops = bm.loops.layers.color.get(bpy_convert.PRELIT)
    added = 0
    for source, slot in sources:
        for f in bmesh.ops.duplicate(bm, geom=source)["geom"]:
            if not isinstance(f, bmesh.types.BMFace):
                continue
            added += 1
            f.material_index = slot
            f.select_set(True)
            for loop in f.loops:
                if on_verts is not None:
                    loop.vert[on_verts][3] = opacity
                if on_loops is not None:
                    loop[on_loops][3] = opacity
    bm.to_mesh(me)
    bm.free()
    me.update()
    obj.active_material_index = edit.new[0][1]
    return added, full


def remove_layer(obj, picked, slot: int) -> int:
    """Delete the layer ``slot`` from the picked faces. Returns the faces deleted."""
    me = obj.data
    edit = _Layers(me)
    slots = run_slots(obj, slot)
    n = slots.index(slot)
    of_run = np.isin(edit.slot, slots)
    faces = edit.members(picked & of_run) & of_run if (picked & of_run).any() else picked & of_run
    if not (faces & (edit.slot == slot)).any():
        return 0
    if (faces != of_run).any():  # the other faces keep the material as it is
        slots = edit.split(faces, slots)
        slot = slots[n]
    dead = edit.slot == slot
    for s in slots[n + 1 :]:  # the layers above move down
        mat = edit.mats[s]
        if mat.users > 1:
            mat = edit.mats[s] = mat.copy()
        mat.madagascar_rw.tfb_unknown_2d8 -= 1
    del edit.mats[slot]
    edit.slot[edit.slot > slot] -= 1
    edit.write()
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    doomed = [bm.faces[i] for i in np.nonzero(dead)[0].tolist()]
    bmesh.ops.delete(bm, geom=doomed, context="FACES")
    bm.to_mesh(me)
    bm.free()
    me.update()
    obj.active_material_index = slot - 1
    return int(dead.sum())


def drop_unused(obj, names) -> None:
    """Remove the slots of these materials that no face uses, the top layer first."""
    me = obj.data
    edit = _Layers(me)
    count = len(edit.mats)
    active = obj.active_material
    for i in reversed(range(count)):
        mat = edit.mats[i]
        covered = i + 1 < len(edit.mats) and layer_of(edit.mats[i + 1]) > layer_of(mat)
        if mat is None or mat.name not in names or covered or (edit.slot == i).any():
            continue
        del edit.mats[i]
        edit.slot[edit.slot > i] -= 1
    if len(edit.mats) != count:
        edit.write()
        me.update()
        if active is not None:
            obj.active_material_index = max(me.materials.find(active.name), 0)


def _own_vertices(me, slots) -> bool:
    """The importer shares vertices between layers where they are identical. Split them,
    or the opacity of one layer would change the others too."""
    corner = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", corner)
    faces = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("material_index", faces)
    size = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("loop_total", size)
    mine = np.repeat(np.isin(faces, slots), size)
    if not np.isin(corner[mine], corner[~mine]).any():
        return False
    bm = bmesh.new()
    bm.from_mesh(me)
    order = bm.faces.layers.int.new("madagascar_order")
    for i, f in enumerate(bm.faces):
        f[order] = i
    bmesh.ops.split(bm, geom=[f for f in bm.faces if f.material_index in slots])
    bm.faces.sort(key=lambda f: f[order])  # the draw order in the game
    bm.faces.layers.int.remove(order)
    bm.to_mesh(me)
    bm.free()
    me.update()
    return True


def _select_slot(me, slot: int) -> None:
    """Select the visible faces of one slot, and nothing else."""
    faces = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("material_index", faces)
    _select_faces(me, faces == slot)


def _select_faces(me, pick) -> None:
    n = len(me.polygons)
    hide = np.empty(n, bool)
    me.polygons.foreach_get("hide", hide)
    pick = pick & ~hide
    corner = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", corner)
    edge = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("edge_index", edge)
    size = np.empty(n, np.int32)
    me.polygons.foreach_get("loop_total", size)
    used = np.repeat(pick, size)
    for elems, index in ((me.vertices, corner), (me.edges, edge)):
        sel = np.zeros(len(elems), bool)
        sel[index[used]] = True
        elems.foreach_set("select", sel)
    me.polygons.foreach_set("select", pick)
    me.update()


# --- operators


def _render_mesh(obj) -> bool:
    return (
        obj is not None
        and obj.type == "MESH"
        and not obj.madagascar_bsp.is_overlay
        and not (obj.madagascar_bsp.is_bsp and obj.madagascar_bsp.variant == "Col")
    )


def _picked(obj, editing: bool):
    """Edit Mode: the selected faces. Else all faces of the active layered material."""
    faces = np.empty(len(obj.data.polygons), bool)
    if editing:
        obj.data.polygons.foreach_get("select", faces)
        return faces
    slot = np.empty(len(faces), np.int32)
    obj.data.polygons.foreach_get("material_index", slot)
    return np.isin(slot, run_slots(obj, obj.active_material_index))


class _LayerOperator:
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    @classmethod
    def poll(cls, context):
        return context.mode in {"OBJECT", "EDIT_MESH"} and _render_mesh(context.object)

    def execute(self, context):
        obj = context.object
        editing = context.mode == "EDIT_MESH"
        if obj.material_slots:
            obj.active_material_index = ground.active_slot(obj)
        if editing:
            bpy.ops.object.mode_set(mode="OBJECT")
        me = obj.data
        merge = not ground.has_copies(me)  # merged, or no layers yet
        selected = np.empty(len(me.polygons), bool)
        me.polygons.foreach_get("select", selected)
        ground.split(me)
        try:
            return self.run(context, obj, editing)
        finally:
            if merge and any(layer_of(m) for m in me.materials):
                ground.join(obj)
                if len(me.polygons) == len(selected):
                    _select_faces(me, selected)
                slots = run_slots(obj, obj.active_material_index)
                ground.activate(obj, slots.index(obj.active_material_index) if slots else 0)
            if editing:
                bpy.ops.object.mode_set(mode="EDIT")


class MADAGASCAR_OT_add_layer(_LayerOperator, bpy.types.Operator):
    """Blend another texture over the faces. Edit Mode: on the selected faces.
    Object Mode: everywhere the active material is used"""

    bl_idname = "madagascar.add_layer"
    bl_label = "Add Texture Layer"

    texture: StringProperty(
        name="Texture",
        description="Texture name in the level's TXD. Suggests the textures loaded in this file",
        search=_search_textures,
    )
    opacity: FloatProperty(
        name="Opacity",
        description="Opacity to start with. Paint it afterwards to fade the texture in and out",
        subtype="FACTOR",
        min=0.0,
        max=1.0,
        default=0.5,
    )

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def run(self, context, obj, editing):
        if not self.texture:
            self.report({"ERROR"}, "Choose a texture for the new layer")
            return {"CANCELLED"}
        if not any(s.material for s in obj.material_slots):
            self.report({"ERROR"}, "The object needs a material first: that is the base layer")
            return {"CANCELLED"}
        picked = _picked(obj, editing)
        if not picked.any():
            self.report({"ERROR"}, "Select the faces that should get the layer")
            return {"CANCELLED"}
        added, full = add_layer(obj, picked, self.texture, self.opacity)
        if full:
            text = f"{full} face(s) have {MAX_LAYERS} layers already, the most possible"
            self.report({"WARNING"} if added else {"ERROR"}, text)
        if not added:
            return {"CANCELLED"}
        _show_all(context)
        self.report({"INFO"}, f"Added {self.texture} on {added} face(s)")
        return {"FINISHED"}


class MADAGASCAR_OT_remove_layer(_LayerOperator, bpy.types.Operator):
    """Remove this texture layer. Edit Mode: only from the selected faces.
    Object Mode: everywhere this material is used"""

    bl_idname = "madagascar.remove_layer"
    bl_label = "Remove Texture Layer"

    slot: IntProperty(options={"HIDDEN"})

    def run(self, context, obj, editing):
        if self.slot not in run_slots(obj, self.slot)[1:]:
            self.report({"ERROR"}, "That is no layer")
            return {"CANCELLED"}
        obj.active_material_index = self.slot
        n = remove_layer(obj, _picked(obj, editing), self.slot)
        if not n:
            self.report({"ERROR"}, "Select faces that have this layer")
            return {"CANCELLED"}
        self.report({"INFO"}, f"Removed the layer from {n} face(s)")
        return {"FINISHED"}


class MADAGASCAR_OT_select_layer(_LayerOperator, bpy.types.Operator):
    """Edit this layer. The UV editor shows its UVs in Edit Mode"""

    bl_idname = "madagascar.select_layer"
    bl_label = "Select Layer"

    slot: IntProperty(options={"HIDDEN"})

    def execute(self, context):
        obj = context.object
        if not ground.is_merged(obj):
            return super().execute(context)
        slots = run_slots(obj, self.slot)
        obj.active_material_index = self.slot
        ground.activate(obj, slots.index(self.slot) if slots else 0)
        return {"FINISHED"}

    def run(self, context, obj, editing):
        obj.active_material_index = self.slot
        if editing:
            _show_all(context)
            _select_slot(obj.data, self.slot)
        return {"FINISHED"}


class MADAGASCAR_OT_fill_layer(_LayerOperator, bpy.types.Operator):
    """Set the opacity of the active layer. Edit Mode: on the selected faces.
    Object Mode: everywhere"""

    bl_idname = "madagascar.fill_layer"
    bl_label = "Fill"

    opacity: FloatProperty(name="Opacity", subtype="FACTOR", min=0.0, max=1.0, default=1.0)

    def run(self, context, obj, editing):
        me, slot = obj.data, obj.active_material_index
        if me.color_attributes.get(bpy_convert.PRELIT) is None:
            bpy_convert.set_vertex_colors(me)
        _own_vertices(me, [slot])
        faces = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get("material_index", faces)
        picked = _picked(obj, editing)
        if picked.any():  # whichever copy was clicked
            picked = _Layers(me).members(picked)
        picked &= faces == slot
        if not picked.any():
            self.report({"ERROR"}, "Select faces that have this layer")
            return {"CANCELLED"}
        bpy_convert.set_face_alpha(me, picked, self.opacity)
        return {"FINISHED"}


def _show_all(context) -> None:
    """End the view of a single layer; an isolated island stays."""
    state = context.scene.madagascar_islands
    if state.layer:
        state.layer = 0
        islands.apply_view(context, state.active)


# --- panel


class MADAGASCAR_PT_layers(bpy.types.Panel):
    bl_label = "Texture Layers"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Madagascar"

    def draw(self, context):
        layout = self.layout
        obj = context.object
        if paint.running():
            paint.draw_brush(layout, context)
            return
        slots = run_slots(obj, obj.active_material_index) if _render_mesh(obj) else []
        if slots:
            self.draw_stack(layout, obj, slots)
        else:
            row = layout.row()
            row.active = False
            row.label(text="Select an object with a material")
        layout.separator()
        paint.draw_brush(layout, context)
        if _render_mesh(obj) and not ground.has_copies(obj.data):
            return  # one mesh: there are no copies to choose from
        layout.separator()
        if slots:
            layout.operator(ground.MADAGASCAR_OT_merge_layers.bl_idname, icon="MESH_GRID")
        state = context.scene.madagascar_islands
        row = layout.row(align=True)
        shown = max(3, len(slots), state.layer)
        for layer, text in enumerate(("All", *NAMES[:shown])):
            row.operator(
                islands.MADAGASCAR_OT_show_layer.bl_idname, text=text, depress=state.layer == layer
            ).layer = layer
        if state.layer:
            col = layout.column(align=True)
            col.label(text="Moving vertices now leaves", icon="ERROR")
            col.label(text="the hidden layers behind", icon="BLANK1")
        if context.mode == "EDIT_MESH":
            layout.operator(islands.MADAGASCAR_OT_select_stacked.bl_idname, icon="STICKY_UVS_LOC")

    def draw_stack(self, layout, obj, slots):
        active = ground.active_slot(obj)
        box = layout.box()
        col = box.column(align=True)
        for n, slot in reversed(list(enumerate(slots))):  # the top layer on top
            mat = obj.material_slots[slot].material
            row = col.row(align=True)
            sub = row.row(align=True)
            sub.ui_units_x = 3
            sub.operator(
                MADAGASCAR_OT_select_layer.bl_idname,
                text=NAMES[n] if n < len(NAMES) else f"{n + 1}th",
                depress=slot == active,
            ).slot = slot
            image = _image(mat)
            icon = image.preview_ensure().icon_id if image is not None else 0
            if mat is not None and mat.madagascar_rw.is_rw:
                row.prop(mat.madagascar_rw, "texture_name", text="", icon_value=icon)
            else:
                row.label(text=mat.name if mat else "No material", icon_value=icon)
            if n:
                row.operator(MADAGASCAR_OT_remove_layer.bl_idname, text="", icon="X").slot = slot
            else:
                row.label(text="", icon="BLANK1")
        row = box.row()
        row.enabled = len(slots) < MAX_LAYERS or bpy.context.mode == "EDIT_MESH"
        row.operator(MADAGASCAR_OT_add_layer.bl_idname, text="Add Layer", icon="ADD")

        mat = obj.material_slots[active].material
        if mat is None or not mat.madagascar_rw.is_rw:
            return
        p = mat.madagascar_rw
        col = layout.column()
        col.use_property_split = True
        col.use_property_decorate = False
        col.prop(p, "color_picker")
        ui.draw_motion(layout, p)
        if active != slots[0]:
            row = layout.row(align=True)
            row.operator(
                paint.MADAGASCAR_OT_paint_texture.bl_idname, text="Paint", icon="BRUSH_DATA"
            ).texture = p.texture_name
            row.operator(MADAGASCAR_OT_fill_layer.bl_idname, text="Hide All").opacity = 0.0
            row.operator(MADAGASCAR_OT_fill_layer.bl_idname, text="Show All").opacity = 1.0


def _image(mat):
    node = mat.node_tree.nodes.get(materials.TEX_NODE) if mat and mat.node_tree else None
    return node.image if node is not None else None


classes = (
    MADAGASCAR_OT_add_layer,
    MADAGASCAR_OT_remove_layer,
    MADAGASCAR_OT_select_layer,
    MADAGASCAR_OT_fill_layer,
    MADAGASCAR_PT_layers,
)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
