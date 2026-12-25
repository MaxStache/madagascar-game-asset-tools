"""Work on one geometry island, or one texture layer, of a level at a time.

Levels keep their areas far apart in one world. An island is a group of faces
separated from the rest by a wide gap on the ground plane, over all BSP
objects of the scene together (so render and collision stay matched).

Isolating an island is display only, no vertex moves:
  Edit Mode    everything outside the island is hidden like with H, so
               select-all and friends cannot touch it
  Object Mode  ignores hidden faces, so a temporary modifier cuts the rest
               away; the exporter switches it off
"""

import math

import bmesh
import bpy
import numpy as np
from bpy.props import (
    CollectionProperty,
    FloatProperty,
    FloatVectorProperty,
    IntProperty,
    PointerProperty,
    StringProperty,
)
from mathutils import Vector

from . import materials
from .props import can_take_parts, targets_of

MODIFIER = "Island View (do not apply)"
NODE_GROUP = "Madagascar Island View"
MAX_CELLS = 1024  # grid resolution limit per axis
FAR = 1e6


# --- finding islands


def _face_bounds(obj):
    """World-space (min, max) corner per face, each (n, 3)."""
    me = obj.data
    n = len(me.polygons)
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    mw = np.array(obj.matrix_world, np.float64)
    co = co.reshape(-1, 3).astype(np.float64) @ mw[:3, :3].T + mw[:3, 3]
    corner = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", corner)
    start = np.empty(n, np.int32)
    me.polygons.foreach_get("loop_start", start)
    pts = co[corner]
    return np.minimum.reduceat(pts, start), np.maximum.reduceat(pts, start)


def _cluster(lo, hi, gap):
    """Label faces by connected cells of a ground grid. Anything further apart
    than ``gap`` is separate."""
    origin = lo[:, :2].min(0)
    extent = (hi[:, :2].max(0) - origin).max()
    # neighbouring cells connect, so two cells span the gap
    cell = max(gap / 2, extent / MAX_CELLS, 1e-9)
    a = ((lo[:, :2] - origin) // cell).astype(np.int64)
    b = ((hi[:, :2] - origin) // cell).astype(np.int64)
    nx, ny = b.max(0) + 1
    # fill the cell rectangle of every face (2D difference array)
    diff = np.zeros((nx + 1, ny + 1), np.int64)
    np.add.at(diff, (a[:, 0], a[:, 1]), 1)
    np.add.at(diff, (b[:, 0] + 1, b[:, 1] + 1), 1)
    np.add.at(diff, (a[:, 0], b[:, 1] + 1), -1)
    np.add.at(diff, (b[:, 0] + 1, a[:, 1]), -1)
    filled = diff.cumsum(0).cumsum(1)[:-1, :-1] > 0

    label = np.zeros((nx, ny), np.int64)
    todo = set(zip(*(c.tolist() for c in np.nonzero(filled)), strict=True))
    count = 0
    while todo:
        stack = [todo.pop()]
        while stack:
            x, y = stack.pop()
            label[x, y] = count
            for c in [(x + i, y + j) for i in (-1, 0, 1) for j in (-1, 0, 1)]:
                if c in todo:
                    todo.remove(c)
                    stack.append(c)
        count += 1
    return label[a[:, 0], a[:, 1]], count


def _merge_overlapping(boxes):
    """Merge boxes that overlap on the ground, so that a box alone tells which
    island a point belongs to. boxes: [(min, max, faces)]"""
    out = []
    for lo, hi, n in boxes:
        while True:
            hit = next(
                (o for o in out if (lo[:2] <= o[1][:2]).all() and (hi[:2] >= o[0][:2]).all()), None
            )
            if hit is None:
                break
            out = [o for o in out if o is not hit]
            lo, hi, n = np.minimum(lo, hit[0]), np.maximum(hi, hit[1]), n + hit[2]
        out.append((lo, hi, n))
    return out


def find_islands(objects, gap):
    """[(min, max, faces)] in world space, largest first."""
    bounds = [_face_bounds(o) for o in objects if len(o.data.polygons)]
    if not bounds:
        return []
    lo = np.concatenate([b[0] for b in bounds])
    hi = np.concatenate([b[1] for b in bounds])
    label, count = _cluster(lo, hi, gap)
    boxes = []
    for i in range(count):
        m = label == i
        boxes.append((lo[m].min(0), hi[m].max(0), int(m.sum())))
    return sorted(_merge_overlapping(boxes), key=lambda b: -b[2])


# --- isolating


def _world_objects(scene, *, overlays=False):
    return [
        o
        for o in scene.objects
        if o.type == "MESH"
        and (
            targets_of(o)
            or (o.madagascar_bsp.is_bsp and o.madagascar_bsp.variant != "Sky")
            or (overlays and o.madagascar_bsp.is_overlay)
        )
    ]


def _view_box(islands, index):
    """The island's ground box, grown half way to its nearest neighbour to
    leave room for new geometry."""
    lo, hi = np.array(islands[index].box_min), np.array(islands[index].box_max)
    room = FAR
    for i, other in enumerate(islands):
        if i != index:
            sep = np.maximum(np.array(other.box_min) - hi, lo - np.array(other.box_max))
            room = min(room, max(sep[:2].max(), 0.0) / 2)
    return lo[:2] - room, hi[:2] + room


def _node_group():
    """Delete points whose world X/Y is outside Min/Max."""
    ng = bpy.data.node_groups.get(NODE_GROUP)
    if ng is not None:
        return ng
    ng = bpy.data.node_groups.new(NODE_GROUP, "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    nodes, link = ng.nodes, ng.links.new
    group_in, group_out = nodes.new("NodeGroupInput"), nodes.new("NodeGroupOutput")
    delete = nodes.new("GeometryNodeDeleteGeometry")
    delete.domain = "POINT"
    info = nodes.new("GeometryNodeObjectInfo")
    info.transform_space = "ORIGINAL"
    link(nodes.new("GeometryNodeSelfObject").outputs[0], info.inputs["Object"])
    world = nodes.new("FunctionNodeTransformPoint")
    link(nodes.new("GeometryNodeInputPosition").outputs[0], world.inputs["Vector"])
    link(info.outputs["Transform"], world.inputs["Transform"])
    xyz = nodes.new("ShaderNodeSeparateXYZ")
    link(world.outputs[0], xyz.inputs[0])
    outside = None
    for name, axis, op in (
        ("Min X", 0, "LESS_THAN"),
        ("Min Y", 1, "LESS_THAN"),
        ("Max X", 0, "GREATER_THAN"),
        ("Max Y", 1, "GREATER_THAN"),
    ):
        ng.interface.new_socket(name, in_out="INPUT", socket_type="NodeSocketFloat")
        test = nodes.new("ShaderNodeMath")
        test.operation = op
        link(xyz.outputs[axis], test.inputs[0])
        link(group_in.outputs[name], test.inputs[1])
        if outside is None:
            outside = test
        else:
            either = nodes.new("ShaderNodeMath")
            either.operation = "MAXIMUM"
            link(outside.outputs[0], either.inputs[0])
            link(test.outputs[0], either.inputs[1])
            outside = either
    link(group_in.outputs["Geometry"], delete.inputs["Geometry"])
    link(outside.outputs[0], delete.inputs["Selection"])
    link(delete.outputs[0], group_out.inputs[0])
    return ng


def _set_modifier(obj, box):
    mod = obj.modifiers.get(MODIFIER)
    if box is None:
        if mod is not None:
            obj.modifiers.remove(mod)
        return
    if mod is None:
        mod = obj.modifiers.new(MODIFIER, "NODES")
        mod.node_group = _node_group()
        mod.show_in_editmode = False
        mod.show_render = False
    values = dict(zip(("Min X", "Min Y", "Max X", "Max Y"), (*box[0], *box[1]), strict=True))
    for item in mod.node_group.interface.items_tree:
        if item.name in values:
            mod[item.identifier] = float(values[item.name])
    obj.update_tag()


def face_stacks(me, co=None, corner=None, start=None):
    """ID per face, the same for all faces with the same corner positions."""
    if co is None:
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        corner = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", corner)
        start = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get("loop_start", start)
    if not start.size:
        return np.zeros(0, np.int64)
    pos = np.unique(np.round(co, 2) + 0.0, axis=0, return_inverse=True)[1].reshape(-1)
    # order-independent hash of the corner positions
    rnd = np.random.default_rng(0).integers(1, 2**63, pos.max() + 1, dtype=np.uint64)
    return np.unique(np.add.reduceat(rnd[pos[corner]], start), return_inverse=True)[1].reshape(-1)


def _face_layers(obj, co, corner, start):
    """Texture layer per face: 0 = base, 1 = first blended copy, ...

    The game blends terrain textures by repeating the same faces with another
    material and vertex alpha. Faces with the same corner positions form a
    stack, and every material in it is one layer: opaque ones first, then slot
    order. Two-sided faces (same material twice) are one layer."""
    if not start.size:
        return np.zeros(0, np.int64)
    stack = face_stacks(obj.data, co, corner, start)
    slots = obj.material_slots
    order = np.arange(max(len(slots), 1), dtype=np.int64)
    for i, s in enumerate(slots):
        m = s.material
        if m is not None and m.madagascar_rw.is_rw and m.madagascar_rw.tfb_blend_mode:
            order[i] += len(slots)
    mat = np.empty(start.size, np.int32)
    obj.data.polygons.foreach_get("material_index", mat)
    width = order.max() + 1
    keys, which = np.unique(
        stack * width + order[np.clip(mat, 0, order.size - 1)], return_inverse=True
    )
    first = np.searchsorted(keys, keys // width * width)
    return (np.arange(keys.size) - first)[which.reshape(-1)]


def mark_layer_materials(obj) -> None:
    """Tell the material previews which materials are used as upper layers."""
    me = obj.data
    if not len(me.polygons):
        return
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    corner = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", corner)
    start = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("loop_start", start)
    slot = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("material_index", slot)
    for i in np.unique(slot[_face_layers(obj, co.reshape(-1, 3), corner, start) > 0]).tolist():
        if i < len(obj.material_slots) and (mat := obj.material_slots[i].material):
            materials.mark_layer(mat)


def _set_hidden(obj, box, layer):
    """Hide everything outside the box (None: no limit) and all texture layers
    but ``layer`` (0: all, 3: third and up) in Edit Mode."""
    me = obj.data
    nv, ne, nl = len(me.vertices), len(me.edges), len(me.loops)
    co = np.empty(nv * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    outside = np.zeros(nv, bool)
    if box is not None:
        mw = np.array(obj.matrix_world, np.float64)
        xy = co.astype(np.float64) @ mw[:2, :3].T + mw[:2, 3]
        outside = ((xy < box[0]) | (xy > box[1])).any(1)
    corner, corner_edge = np.empty(nl, np.int32), np.empty(nl, np.int32)
    me.loops.foreach_get("vertex_index", corner)
    me.loops.foreach_get("edge_index", corner_edge)
    start = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("loop_start", start)
    face = np.logical_or.reduceat(outside[corner], start) if start.size else np.zeros(0, bool)
    if layer and "madagascar_layers" not in me.attributes:  # merged: no copies to hide
        face |= np.minimum(_face_layers(obj, co, corner, start), 2) != layer - 1

    # vertices and edges go with their faces, loose ones with the box
    corner_shown = ~np.repeat(face, np.diff(np.append(start, nl)))
    vert, edge = outside.copy(), np.zeros(ne, bool)
    vert[corner], edge[corner_edge] = True, True
    vert[corner[corner_shown]], edge[corner_edge[corner_shown]] = False, False
    ev = np.empty(ne * 2, np.int32)
    me.edges.foreach_get("vertices", ev)
    edge |= vert[ev.reshape(-1, 2)].any(1)

    for elems, hidden in ((me.vertices, vert), (me.edges, edge), (me.polygons, face)):
        elems.foreach_set("hide", hidden)
        if hidden.any():  # hidden elements must not stay selected
            sel = np.empty(len(elems), bool)
            elems.foreach_get("select", sel)
            elems.foreach_set("select", sel & ~hidden)
    me.update()


def apply_view(context, index):
    """Show only island ``index`` (-1: all), limited to the chosen texture layer."""
    scene = context.scene
    state = scene.madagascar_islands
    editing = context.mode == "EDIT_MESH"
    if editing:
        bpy.ops.object.mode_set(mode="OBJECT")
    context.view_layer.update()
    box = _view_box(state.items, index) if index >= 0 else None
    for obj in _world_objects(scene, overlays=True):
        _set_modifier(obj, box)
        # a mesh shared by several parts has one hide state: leave it alone
        if not targets_of(obj) or obj.data.users == 1:
            _set_hidden(obj, box, state.layer)
    if box is None:
        ng = bpy.data.node_groups.get(NODE_GROUP)
        if ng is not None and ng.users == 0:
            bpy.data.node_groups.remove(ng)
    state.active = index
    if editing:
        bpy.ops.object.mode_set(mode="EDIT")


def _frame(context, lo, hi):
    """Point the 3D views of this screen at a world-space box."""
    if context.screen is None:
        return
    lo, hi = Vector(lo), Vector(hi)
    for area in context.screen.areas:
        if area.type != "VIEW_3D":
            continue
        space = area.spaces.active
        region = next((r for r in area.regions if r.type == "WINDOW"), None)
        r3d = space.region_3d
        if region is None or r3d is None:
            continue
        aspect = max(region.width, region.height) / max(min(region.width, region.height), 1)
        if r3d.view_perspective == "CAMERA":
            r3d.view_perspective = "PERSP"
        r3d.view_location = (lo + hi) / 2
        # the lens covers the longer side of the region (72 mm wide)
        r3d.view_distance = (hi - lo).length / 2 / math.sin(math.atan(36 / space.lens)) * aspect


def frame_largest(context) -> None:
    items = context.scene.madagascar_islands.items
    if items:
        _frame(context, items[0].box_min, items[0].box_max)


def scan(context) -> int:
    """Find the islands again (ends isolation). Returns how many there are."""
    scene = context.scene
    state = scene.madagascar_islands
    for obj in context.objects_in_mode_unique_data if context.mode == "EDIT_MESH" else ():
        obj.update_from_editmode()
    if state.active >= 0 or state.layer:
        state.layer = 0
        apply_view(context, -1)
    context.view_layer.update()
    objects = _world_objects(scene)
    scale = next(
        (o.madagascar_bsp.import_scale for o in objects if can_take_parts(o)), 1.0
    )
    renamed = [
        (i.name, (Vector(i.box_min) + Vector(i.box_max)) / 2)
        for i in state.items
        if not i.name.startswith("Island ")
    ]
    state.items.clear()
    state.index = 0
    for n, (lo, hi, faces) in enumerate(find_islands(objects, state.gap * scale), 1):
        item = state.items.add()
        item.name = next(
            (name for name, c in renamed if all(lo[a] <= c[a] <= hi[a] for a in (0, 1))),
            f"Island {n}",
        )
        item.box_min, item.box_max, item.faces = lo, hi, faces
    return len(state.items)


# --- UI


class MadagascarIsland(bpy.types.PropertyGroup):
    name: StringProperty(name="Name")
    box_min: FloatVectorProperty(size=3)
    box_max: FloatVectorProperty(size=3)
    faces: IntProperty()


class MadagascarIslands(bpy.types.PropertyGroup):
    items: CollectionProperty(type=MadagascarIsland)
    index: IntProperty(name="Island")
    active: IntProperty(default=-1)  # isolated island, -1 = all shown
    layer: IntProperty(default=0)  # texture layer shown in Edit Mode, 0 = all
    gap: FloatProperty(
        name="Min Gap",
        description="Geometry further apart than this is a separate island "
        "(game units; 100 are one metre at the default import scale)",
        default=1000.0,
        min=1.0,
    )


class MADAGASCAR_OT_scan_islands(bpy.types.Operator):
    """Find the separate geometry islands of the imported BSPs (shows everything again)"""

    bl_idname = "madagascar.scan_islands"
    bl_label = "Find Islands"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    @classmethod
    def poll(cls, context):
        return context.mode in {"OBJECT", "EDIT_MESH"}

    def execute(self, context):
        self.report({"INFO"}, f"Found {scan(context)} island(s)")
        return {"FINISHED"}


class MADAGASCAR_OT_isolate_island(bpy.types.Operator):
    """Show and frame only this island. Nothing is moved, and export still writes the whole level"""

    bl_idname = "madagascar.isolate_island"
    bl_label = "Isolate Island"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    index: IntProperty(options={"HIDDEN"})

    @classmethod
    def poll(cls, context):
        return context.mode in {"OBJECT", "EDIT_MESH"}

    def execute(self, context):
        state = context.scene.madagascar_islands
        if not 0 <= self.index < len(state.items):
            self.report({"ERROR"}, "No such island: use Find Islands")
            return {"CANCELLED"}
        apply_view(context, self.index)
        state.index = self.index
        item = state.items[self.index]
        _frame(context, item.box_min, item.box_max)
        return {"FINISHED"}


class MADAGASCAR_OT_show_all_islands(bpy.types.Operator):
    """Show the whole level again"""

    bl_idname = "madagascar.show_all_islands"
    bl_label = "Show All"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    @classmethod
    def poll(cls, context):
        return context.mode in {"OBJECT", "EDIT_MESH"}

    def execute(self, context):
        apply_view(context, -1)
        items = context.scene.madagascar_islands.items
        if items:
            _frame(
                context,
                [min(i.box_min[a] for i in items) for a in range(3)],
                [max(i.box_max[a] for i in items) for a in range(3)],
            )
        return {"FINISHED"}


class MADAGASCAR_OT_show_layer(bpy.types.Operator):
    """Show one texture layer in Edit Mode. Terrain textures are blended by stacking copies of the
    same faces: an opaque base and copies faded by vertex alpha"""

    bl_idname = "madagascar.show_layer"
    bl_label = "Show Texture Layer"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    layer: IntProperty(min=0, options={"HIDDEN"})

    @classmethod
    def poll(cls, context):
        return context.mode in {"OBJECT", "EDIT_MESH"}

    def execute(self, context):
        state = context.scene.madagascar_islands
        state.layer = self.layer
        apply_view(context, state.active)
        return {"FINISHED"}


class MADAGASCAR_OT_select_stacked(bpy.types.Operator):
    """Also select every copy at exactly the same place as the selection, so that all texture
    layers move together"""

    bl_idname = "madagascar.select_stacked"
    bl_label = "Select Stacked Copies"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    @classmethod
    def poll(cls, context):
        return context.mode == "EDIT_MESH"

    def execute(self, context):
        use_vert, use_edge, _ = context.tool_settings.mesh_select_mode
        meshes = []
        wanted = set()
        for obj in context.objects_in_mode_unique_data:
            bm = bmesh.from_edit_mesh(obj.data)
            bm.verts.index_update()
            mw = obj.matrix_world
            digits = 2 - round(math.log10(obj.madagascar_bsp.import_scale))
            pos = [tuple(round(c, digits) for c in mw @ v.co) for v in bm.verts]
            if use_vert:
                elems = [(v, pos[v.index]) for v in bm.verts if not v.hide]
            else:
                elems = [
                    (e, frozenset(pos[v.index] for v in e.verts))
                    for e in (bm.edges if use_edge else bm.faces)
                    if not e.hide
                ]
            wanted.update(key for e, key in elems if e.select)
            meshes.append((obj, bm, elems))
        added = 0
        for obj, bm, elems in meshes:
            for e, key in elems:
                if not e.select and key in wanted:
                    e.select_set(True)
                    added += 1
            if use_vert:
                bm.select_flush(True)
            else:
                bm.select_flush_mode()
            bmesh.update_edit_mesh(obj.data, loop_triangles=False, destructive=False)
        self.report({"INFO"}, f"Added {added} stacked copies")
        return {"FINISHED"}


class MADAGASCAR_UL_islands(bpy.types.UIList):
    def draw_item(self, context, layout, data, item, icon, active_data, active_property, index):
        row = layout.row(align=True)
        op = row.operator(
            MADAGASCAR_OT_isolate_island.bl_idname,
            text=item.name,
            icon="HIDE_OFF" if data.active == index else "VIEWZOOM",
            depress=data.active == index,
        )
        op.index = index
        sub = row.row()
        sub.alignment = "RIGHT"
        sub.label(text=f"{item.faces:,}")


class MADAGASCAR_PT_islands(bpy.types.Panel):
    bl_label = "Level Islands"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Madagascar"

    def draw(self, context):
        state = context.scene.madagascar_islands
        layout = self.layout
        # Blender zooms by a fraction of the distance to the view pivot, which in a
        # level is easily 100s of metres off; Auto Depth uses what is under the mouse
        inputs = context.preferences.inputs
        layout.prop(inputs, "use_mouse_depth_navigate", text="Precise Zoom (Auto Depth)")
        if state.items:
            layout.template_list(
                "MADAGASCAR_UL_islands", "", state, "items", state, "index", rows=6
            )
            if 0 <= state.index < len(state.items):
                layout.prop(state.items[state.index], "name", text="Rename")
            row = layout.row()
            row.enabled = state.active >= 0
            row.operator(MADAGASCAR_OT_show_all_islands.bl_idname, icon="WORLD")
        layout.prop(state, "gap")
        layout.operator(MADAGASCAR_OT_scan_islands.bl_idname, icon="FILE_REFRESH")


classes = (
    MadagascarIsland,
    MadagascarIslands,
    MADAGASCAR_OT_scan_islands,
    MADAGASCAR_OT_isolate_island,
    MADAGASCAR_OT_show_all_islands,
    MADAGASCAR_OT_show_layer,
    MADAGASCAR_OT_select_stacked,
    MADAGASCAR_UL_islands,
    MADAGASCAR_PT_islands,
)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.madagascar_islands = PointerProperty(type=MadagascarIslands)


def unregister():
    del bpy.types.Scene.madagascar_islands
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
