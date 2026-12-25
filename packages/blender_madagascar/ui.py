"""Panels and helper operators."""

import json

import bmesh
import bpy
from bpy.props import BoolProperty, FloatProperty, FloatVectorProperty, IntProperty, PointerProperty, StringProperty

from . import bpy_convert, islands, materials, swatch, textures
from .props import (
    FACE_FLAGS,
    COL_FLAGS,
    MERGE_FIELDS,
    MOTION_PRESETS,
    VARIANT_ITEMS,
    can_take_parts,
    col_flag_prop,
    missing_targets,
    set_merge_target,
    targets_of,
)


def _template_summary(obj) -> list[str]:
    text = obj.madagascar_bsp.template_json
    if not text:
        return ["No world data stored (export uses another BSP of this variant)"]
    d = json.loads(text)
    lines = [
        f"Stamp {d['stamp']:#010x}   flags {d['world_flags']:#010x}",
        f"FE {d['fe_version']:#010x}   matfx on sectors: {d['sector_matfx']}",
    ]
    try:
        from madformats.sections.TFB.TFBWORLD_800000B0 import RW_TFB_WorldExtB0
        from madformats.worldbuild.serialize import template_from_dict

        t = template_from_dict(d)
        lines.append(f"{len(t.material_list.materials)} RW material(s) stored")
        for ch in t.world_extension.children:
            if isinstance(ch, RW_TFB_WorldExtB0):
                names = [a.name.decode("latin-1", "replace") for a in ch.animations]
                lines.append(
                    f"0x800000B0 v{ch.version & 0xFF}: {len(ch.animations)} vertex animation(s)"
                    + (f" ({', '.join(names[:4])}{'...' if len(names) > 4 else ''})" if names else "")
                )
            else:
                lines.append(f"world ext {ch.header.type:#x}")
    except Exception as exc:  # noqa: BLE001  # display only
        lines.append(f"(template unreadable: {exc})")
    keys = json.loads(obj.madagascar_bsp.weight_keys_json or "[]")
    if keys:
        lines.append(f"{len(keys)} TFB weight set(s): attributes rw_weight_0..{len(keys) - 1}")
    return lines


def draw_col_flags(layout, data, field: str):
    """Checkboxes for the collision flags in ``field``, and the number they make."""
    col = layout.column(heading="Flags")
    for flag in COL_FLAGS:
        col.prop(data, flag)
    layout.prop(data, field, text="As Number")


class MADAGASCAR_PT_world(bpy.types.Panel):
    bl_label = "Madagascar BSP"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "object"

    @classmethod
    def poll(cls, context):
        return context.object is not None and context.object.type == "MESH"

    def draw(self, context):
        obj = context.object
        p = obj.madagascar_bsp
        layout = self.layout
        if p.is_overlay:
            layout.label(text="Sector overlay (display only, not exported)")
            return
        if not can_take_parts(obj):
            layout.label(text="Merge on Export")
            draw_targets(layout, p)
        if p.merge_render:
            return
        if not p.is_bsp:
            layout.operator(MADAGASCAR_OT_mark_bsp.bl_idname, icon="WORLD")
            return
        col = layout.column()
        col.prop(p, "variant")
        col.prop(p, "source_name")
        col.prop(p, "import_scale")
        row = col.row()
        row.enabled = False
        row.prop(p, "source_path")
        box = layout.box()
        box.label(text=f"Imported: {p.info_sectors} atomic / {p.info_planes} plane sectors")
        for line in _template_summary(obj):
            box.label(text=line)
        row = layout.row()
        row.operator("export_scene.madagascar_bsp", text="Export", icon="EXPORT")
        row.operator(MADAGASCAR_OT_rebuild_all_previews.bl_idname, icon="SHADING_TEXTURE")
        layout.operator(MADAGASCAR_OT_unmark_bsp.bl_idname, icon="X")
        if p.variant == "Col":
            layout.separator()
            layout.label(text="Collision flags")
            row = layout.row(align=True)
            row.operator(MADAGASCAR_OT_col_surface.bl_idname, text="Assign Flags to Selection")


def draw_motion(layout, p):
    """Moving texture of a material."""
    if not (p.textured and p.has_tfb):
        return
    row = layout.row()
    row.prop(p, "motion")
    if not p.motion:
        return
    row.operator_menu_enum(MADAGASCAR_OT_motion_preset.bl_idname, "preset", text="Presets")
    playing = bpy.context.screen is not None and bpy.context.screen.is_animation_playing
    row.operator(
        MADAGASCAR_OT_play_motion.bl_idname, text="", icon="PAUSE" if playing else "PLAY"
    )
    color = p.color_picker
    swatch.draw(layout, "motion", textures._existing(p.texture_name), color, p.tfb_uv_anim)
    names = ["motion_scroll", "motion_sway"]
    if any(p.motion_sway):
        names += ["motion_cycle", "motion_phase"]
    col = layout.column(align=True)
    for name in names:
        split = col.split(factor=0.3, align=True)
        split.label(text=p.bl_rna.properties[name].name)
        row = split.row(align=True)
        row.prop(p, name, index=0, text="U")
        row.prop(p, name, index=1, text="V")


class MADAGASCAR_OT_motion_preset(bpy.types.Operator):
    """Start from a movement the original levels use"""

    bl_idname = "madagascar.motion_preset"
    bl_label = "Texture Motion Preset"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    preset: bpy.props.EnumProperty(
        name="Preset", items=[(k, name, "") for k, (name, _) in MOTION_PRESETS.items()]
    )

    @classmethod
    def poll(cls, context):
        return _shown_material(context) is not None

    def execute(self, context):
        p = _shown_material(context).madagascar_rw
        p.tfb_uv_anim = MOTION_PRESETS[self.preset][1]
        p.motion = True
        return {"FINISHED"}


class MADAGASCAR_OT_play_motion(bpy.types.Operator):
    """Play or stop the texture movement in the 3D view (plays Blender's timeline)"""

    bl_idname = "madagascar.play_motion"
    bl_label = "Play Texture Motion"

    def execute(self, context):
        for mat in bpy.data.materials:  # previews made by an older add-on version
            p = mat.madagascar_rw
            if (
                p.is_rw
                and p.motion
                and mat.node_tree
                and materials.MOTION_NODE not in mat.node_tree.nodes
            ):
                materials.rebuild_preview(mat)
        return bpy.ops.screen.animation_play()


def _shown_material(context):
    """The material of the panel, or the active one in the 3D view."""
    mat = getattr(context, "material", None)
    if mat is None and context.object is not None:
        mat = context.object.active_material
    return mat if mat is not None and mat.madagascar_rw.is_rw else None


class MADAGASCAR_PT_material(bpy.types.Panel):
    bl_label = "RenderWare Material"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "material"

    @classmethod
    def poll(cls, context):
        return context.material is not None

    def draw(self, context):
        mat = context.material
        p = mat.madagascar_rw
        layout = self.layout
        if p.col_surface >= 0:
            layout.label(text="Collision material: flags of the faces using it")
            draw_col_flags(layout, p, "col_surface")
            return
        if not p.is_rw:
            layout.prop(p, "is_rw", text="Use RW Settings")
            layout.label(text="Off: exported with the texture of the first image node")
            return
        box = layout.box()
        box.alert = True
        box.label(text="Edit the material HERE", icon="ERROR")
        box.label(text="Surface / shader nodes are only a preview, not exported")
        if p.info:
            layout.label(text=p.info, icon="INFO")
        col = layout.column()
        col.prop(p, "color_picker")
        row = col.row(align=True)
        row.prop(p, "ambient")
        row.prop(p, "specular")
        row.prop(p, "diffuse")
        col.separator()
        col.prop(p, "textured")
        sub = col.column()
        sub.enabled = p.textured
        sub.prop(p, "texture_name")
        sub.prop(p, "alpha_name")
        sub.prop(p, "filter_mode")
        row = sub.row(align=True)
        row.prop(p, "address_u")
        row.prop(p, "address_v")
        sub.prop(p, "use_mips")
        col.separator()
        col.prop(p, "has_tfb")
        sub = col.column()
        sub.enabled = p.has_tfb
        sub.prop(p, "tfb_flags")
        row = sub.row(align=True)
        row.prop(p, "tfb_stencil")
        sub.prop(p, "tfb_blend_mode")
        row = sub.row(align=True)
        row.prop(p, "tfb_alpha_ref")
        row.prop(p, "tfb_alpha_func")
        sub.prop(p, "tfb_unknown_2d8")
        draw_motion(layout, p)
        layout.operator(MADAGASCAR_OT_rebuild_nodes.bl_idname, icon="NODETREE")


class MADAGASCAR_OT_add_parts(bpy.types.Operator):
    """Export the selected objects as part of the selected BSP. Select a collision BSP as well to
    make them solid. Nothing is joined in Blender, they are merged in the exported file only"""

    bl_idname = "madagascar.add_parts"
    bl_label = "Add Selected to BSP"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and context.object is not None

    def execute(self, context):
        meshes = [
            o
            for o in context.selected_objects
            if o.type == "MESH" and not o.madagascar_bsp.is_overlay
        ]
        # Pieces separated from a BSP still look like that BSP: of those with the same file
        # name, the active one is the BSP, else the biggest
        by_file = {}
        for o in filter(can_take_parts, meshes):
            key = o.madagascar_bsp.source_name or o.name
            size = (o == context.object, len(o.data.polygons))
            if key not in by_file or size > by_file[key][0]:
                by_file[key] = (size, o)
        bsps = [o for _, o in by_file.values()]
        render = [o for o in bsps if o.madagascar_bsp.variant != "Col"]
        col = [o for o in bsps if o.madagascar_bsp.variant == "Col"]
        parts = [o for o in meshes if o not in bsps]
        if not bsps or not parts:
            self.report({"ERROR"}, "Select the new objects and the BSP to put them in")
            return {"CANCELLED"}
        if len(render) > 1 or len(col) > 1:
            self.report({"ERROR"}, "Select only one render BSP and one collision BSP")
            return {"CANCELLED"}
        for o in parts:
            if render:
                set_merge_target(o, "merge_render", render[0])
            if col:
                set_merge_target(o, "merge_col", col[0])
        names = " and ".join(o.name for o in bsps)
        self.report({"INFO"}, f"{len(parts)} object(s) will be exported into {names}")
        return {"FINISHED"}


class MADAGASCAR_OT_remove_parts(bpy.types.Operator):
    """Stop exporting the selected objects as part of a BSP"""

    bl_idname = "madagascar.remove_parts"
    bl_label = "Remove Selected from BSP"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    @classmethod
    def poll(cls, context):
        return any(
            targets_of(o) or missing_targets(o) for o in context.selected_objects
        )

    def execute(self, context):
        for o in context.selected_objects:
            for field in MERGE_FIELDS:
                set_merge_target(o, field, None)
        return {"FINISHED"}


class MADAGASCAR_OT_face_flags(bpy.types.Operator):
    """Collision flags of single faces"""

    bl_idname = "madagascar.face_flags"
    bl_label = "Collision Flags of Faces"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    action: bpy.props.EnumProperty(
        items=(("RESET", "Reset", ""), ("SELECT", "Select Custom", "")), options={"HIDDEN"}
    )

    @classmethod
    def description(cls, context, properties):
        if properties.action == "SELECT":
            return "Select the faces that have their own flags"
        return "The selected faces use the flags of the object again"

    @classmethod
    def poll(cls, context):
        return context.mode == "EDIT_MESH"

    def execute(self, context):
        count = 0
        for obj in context.objects_in_mode_unique_data:
            bm = bmesh.from_edit_mesh(obj.data)
            layer = bm.faces.layers.int.get(FACE_FLAGS)
            if self.action == "SELECT":
                bm.select_mode = {"FACE"}
                context.tool_settings.mesh_select_mode = (False, False, True)
                for f in bm.faces:
                    f.select_set(False)
                for f in bm.faces if layer is not None else ():
                    if f[layer] > 0 and not f.hide:
                        f.select_set(True)
                        count += 1
                bm.select_flush_mode()
            elif layer is not None:
                for f in bm.faces:
                    if f.select and f[layer] > 0:
                        f[layer] = 0
                        count += 1
            bmesh.update_edit_mesh(obj.data, loop_triangles=False, destructive=False)
        done = "Selected" if self.action == "SELECT" else "Reset"
        self.report({"INFO"}, f"{done} {count} face(s) with their own flags")
        return {"FINISHED"}


def draw_targets(layout, p):
    """The BSPs an object is merged into."""
    col = layout.column()
    col.use_property_split = True
    col.use_property_decorate = False
    col.prop(p, "merge_render", icon="OBJECT_DATA")
    col.prop(p, "merge_col", icon="OBJECT_DATA")
    if not p.merge_col:
        return
    obj = p.id_data
    if obj.mode != "EDIT":
        draw_col_flags(col, p, "part_surface")
        row = col.row()
        row.active = False
        row.label(text="Edit Mode: flags of single faces", icon="INFO")
        return
    count = obj.data.total_face_sel
    faces = col.column(heading="Selected Faces")
    faces.enabled = count > 0
    for flag in COL_FLAGS:
        faces.prop(p, flag.replace("col_", "face_", 1))
    row = col.row(align=True)
    row.operator(MADAGASCAR_OT_face_flags.bl_idname, text="Reset").action = "RESET"
    row.operator(MADAGASCAR_OT_face_flags.bl_idname, text="Select Custom").action = "SELECT"


class MADAGASCAR_PT_parts(bpy.types.Panel):
    bl_label = "Merge on Export"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Madagascar"

    @classmethod
    def poll(cls, context):
        obj = context.object
        return obj is not None and obj.type == "MESH" and not obj.madagascar_bsp.is_overlay

    def draw(self, context):
        layout = self.layout
        obj = context.object
        if not can_take_parts(obj):
            draw_targets(layout, obj.madagascar_bsp)
            return
        if len(_same_file(obj)) > 1:  # pieces separated from a BSP
            layout.operator(MADAGASCAR_OT_unmark_bsp.bl_idname, icon="X")
        # the BSP is active: offer the other selected objects, else just say how many it has
        new = sum(
            o != obj
            and o.type == "MESH"
            and obj not in targets_of(o)
            # another BSP is no part, unless it is a piece separated from this one
            and (
                not can_take_parts(o)
                or o.madagascar_bsp.source_name == obj.madagascar_bsp.source_name
            )
            for o in context.selected_objects
        )
        if new:
            layout.operator(
                MADAGASCAR_OT_add_parts.bl_idname, text=f"Add {new} Selected", icon="LINKED"
            )
            return
        count = sum(obj in targets_of(o) for o in context.scene.objects)
        row = layout.row()
        row.active = False
        row.label(text=f"{count} merged" if count else "Select objects, then the BSP")


class MadagascarVertexColor(bpy.types.PropertyGroup):
    # COLOR_GAMMA: the numbers are the stored bytes / 255, like in the game file
    color: FloatVectorProperty(
        name="Color", subtype="COLOR_GAMMA", size=3, min=0.0, max=1.0, default=(1.0, 1.0, 1.0)
    )
    use_color: BoolProperty(name="Set Color", default=True)
    alpha: FloatProperty(name="Opacity", subtype="FACTOR", min=0.0, max=1.0, default=1.0)
    use_alpha: BoolProperty(
        name="Set Opacity",
        description="Also overwrite the vertex alpha, which fades terrain layers into each other",
        default=False,
    )


class MADAGASCAR_OT_set_vertex_color(bpy.types.Operator):
    """Give all vertices of the selected objects this colour (Edit Mode: only selected vertices).
    Replaces the baked lighting there"""

    bl_idname = "madagascar.set_vertex_color"
    bl_label = "Set Vertex Colors"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    @classmethod
    def poll(cls, context):
        return context.mode in {"OBJECT", "EDIT_MESH"}

    def execute(self, context):
        s = context.scene.madagascar_vertex_color
        editing = context.mode == "EDIT_MESH"
        objs = context.objects_in_mode if editing else context.selected_objects
        meshes = {
            o.data for o in objs if o.type == "MESH" and not o.madagascar_bsp.is_overlay
        }
        if not meshes or not (s.use_color or s.use_alpha):
            self.report({"ERROR"}, "Select a mesh object, and enable color or opacity")
            return {"CANCELLED"}
        if editing:  # attribute data is only accessible outside Edit Mode
            bpy.ops.object.mode_set(mode="OBJECT")
        try:
            count = sum(
                bpy_convert.set_vertex_colors(
                    me,
                    tuple(s.color) if s.use_color else None,
                    s.alpha if s.use_alpha else None,
                    selected_only=editing,
                )
                for me in meshes
            )
        finally:
            if editing:
                bpy.ops.object.mode_set(mode="EDIT")
        self.report({"INFO"}, f"Set {count:,} vertices on {len(meshes)} mesh(es)")
        return {"FINISHED"}


class MADAGASCAR_PT_vertex_color(bpy.types.Panel):
    bl_label = "Vertex Colors"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Madagascar"

    def draw(self, context):
        s = context.scene.madagascar_vertex_color
        layout = self.layout
        for toggle, value in (("use_color", "color"), ("use_alpha", "alpha")):
            row = layout.row()
            row.prop(s, toggle)
            sub = row.row()
            sub.enabled = getattr(s, toggle)
            sub.prop(s, value, text="")
        editing = context.mode == "EDIT_MESH"
        layout.operator(
            MADAGASCAR_OT_set_vertex_color.bl_idname,
            text="Set on Selected Vertices" if editing else "Set on Selected Objects",
            icon="GROUP_VCOL",
        )


def _game_preview_update(self, context):
    materials.set_game_preview(self, self.madagascar_game_preview)
    if self.madagascar_game_preview and context.screen is not None:
        for area in context.screen.areas:
            if area.type == "VIEW_3D" and area.spaces.active.shading.type != "RENDERED":
                area.spaces.active.shading.type = "MATERIAL"


class MADAGASCAR_PT_textures(bpy.types.Panel):
    bl_label = "Textures"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Madagascar"

    def draw(self, context):
        self.layout.prop(context.scene, "madagascar_game_preview", toggle=True, icon="SHADING_TEXTURE")
        path = context.scene.madagascar_txd_path
        row = self.layout.row(align=True)
        row.operator_context = "INVOKE_DEFAULT"
        row.operator("import_scene.madagascar_txd", text="Import TXD", icon="TEXTURE")
        if path:
            # same file again, without the file browser
            sub = row.row(align=True)
            sub.operator_context = "EXEC_DEFAULT"
            sub.operator("import_scene.madagascar_txd", text="", icon="FILE_REFRESH").filepath = path


def draw_node_warning(self, context):
    """Shader Editor header: RW materials are not edited through nodes."""
    if context.space_data.tree_type != "ShaderNodeTree":
        return
    mat = context.space_data.id
    if isinstance(mat, bpy.types.Material) and mat.madagascar_rw.is_rw:
        row = self.layout.row()
        row.alert = True
        row.label(text="DON'T EDIT NODES: use Material Properties > RenderWare Material", icon="ERROR")


class MADAGASCAR_OT_col_surface(bpy.types.Operator):
    """Assign collision flags (a COL_<flags> material) to the selected faces"""

    bl_idname = "madagascar.col_surface"
    bl_label = "Assign Collision Flags"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    surface: IntProperty(name="Collision Flags", default=0, min=0, max=0xFFFF)
    col_face_trigger: col_flag_prop("col_face_trigger", "surface", options={"SKIP_SAVE"})
    col_ledge: col_flag_prop("col_ledge", "surface", options={"SKIP_SAVE"})
    col_no_camera: col_flag_prop("col_no_camera", "surface", options={"SKIP_SAVE"})
    col_no_actors: col_flag_prop("col_no_actors", "surface", options={"SKIP_SAVE"})

    def draw(self, context):
        draw_col_flags(self.layout, self, "surface")

    @classmethod
    def poll(cls, context):
        o = context.object
        return o is not None and o.type == "MESH" and context.mode == "EDIT_MESH"

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        obj = context.object
        mat = materials.collision_material(self.surface)
        idx = next((i for i, s in enumerate(obj.material_slots) if s.material == mat), None)
        if idx is None:
            obj.data.materials.append(mat)
            idx = len(obj.material_slots) - 1
        obj.active_material_index = idx
        bpy.ops.object.material_slot_assign()
        return {"FINISHED"}


class MADAGASCAR_OT_rebuild_nodes(bpy.types.Operator):
    """Rebuild the preview node tree from the RW settings (texture, colour, blending)"""

    bl_idname = "madagascar.rebuild_nodes"
    bl_label = "Rebuild Preview Nodes"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    def execute(self, context):
        from . import textures

        mat = context.material
        p = mat.madagascar_rw
        img = textures.get_image(p.texture_name, None) if p.textured and p.texture_name else None
        materials.build_nodes(mat, img)
        return {"FINISHED"}


class MADAGASCAR_OT_rebuild_all_previews(bpy.types.Operator):
    """Rebuild the preview nodes of every RW material in this file (after an add-on update)"""

    bl_idname = "madagascar.rebuild_all_previews"
    bl_label = "Refresh Material Previews"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    def execute(self, context):
        for obj in bpy.data.objects:
            if obj.type == "MESH" and obj.madagascar_bsp.is_bsp:
                if obj.mode == "EDIT":
                    obj.update_from_editmode()
                islands.mark_layer_materials(obj)
        mats = [m for m in bpy.data.materials if m.madagascar_rw.is_rw]
        for mat in mats:
            materials.rebuild_preview(mat)
        self.report({"INFO"}, f"Rebuilt {len(mats)} material preview(s)")
        return {"FINISHED"}


class MADAGASCAR_OT_mark_bsp(bpy.types.Operator):
    """Treat this mesh as a BSP world (world settings come from an imported BSP of the same variant)"""

    bl_idname = "madagascar.mark_bsp"
    bl_label = "Mark as Madagascar BSP"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    variant: bpy.props.EnumProperty(name="Variant", items=VARIANT_ITEMS, default="Opaque")

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        obj = context.object
        p = obj.madagascar_bsp
        p.is_bsp = True
        p.variant = self.variant
        p.import_scale = obj.scale[0] if obj.scale[0] > 0 else 1.0
        p.source_name = f"{obj.name}_{self.variant}.bsp" if not obj.name.endswith(self.variant) else f"{obj.name}.bsp"
        return {"FINISHED"}


def _same_file(obj) -> list:
    """All BSP objects with the file name of this one. The first is the BSP itself: pieces
    separated from it get a number behind the name, and can be bigger."""
    name = obj.madagascar_bsp.source_name
    found = [
        o
        for o in bpy.context.scene.objects
        if o == obj or (can_take_parts(o) and name and o.madagascar_bsp.source_name == name)
    ]

    def rank(o):
        numbered = o.name[-4:-3] == "." and o.name[-3:].isdigit()
        return f"{o.name}.bsp".lower() != name.lower(), numbered, -len(o.data.polygons)

    return sorted(found, key=rank)


class MADAGASCAR_OT_unmark_bsp(bpy.types.Operator):
    """Make the selected objects normal objects again, for example pieces separated from a BSP.
    If the BSP itself is selected along with its pieces, it stays one"""

    bl_idname = "madagascar.unmark_bsp"
    bl_label = "Not a BSP Anymore"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    @classmethod
    def poll(cls, context):
        return context.object is not None and can_take_parts(context.object)

    def execute(self, context):
        picked = [o for o in {context.object, *context.selected_objects} if can_take_parts(o)]
        # Separate leaves the pieces and the BSP selected
        kept = set()
        for o in picked:
            main = _same_file(o)[0]
            if main in picked and any(
                x != main and x.madagascar_bsp.source_name == main.madagascar_bsp.source_name
                for x in picked
            ):
                kept.add(main)
        for o in picked:
            if o not in kept:
                o.madagascar_bsp.is_bsp = False
        text = f"{len(picked) - len(kept)} object(s) are no BSP anymore"
        if kept:
            text += f", {', '.join(sorted(o.name for o in kept))} still is"
        self.report({"INFO"}, text + ". Merge them on export to keep them in the level")
        return {"FINISHED"}


classes = (
    MADAGASCAR_PT_world,
    MADAGASCAR_PT_material,
    MADAGASCAR_OT_col_surface,
    MADAGASCAR_OT_rebuild_nodes,
    MADAGASCAR_OT_motion_preset,
    MADAGASCAR_OT_play_motion,
    MADAGASCAR_OT_rebuild_all_previews,
    MADAGASCAR_OT_mark_bsp,
    MADAGASCAR_OT_unmark_bsp,
    MADAGASCAR_OT_face_flags,
    MADAGASCAR_OT_add_parts,
    MADAGASCAR_OT_remove_parts,
    MADAGASCAR_PT_parts,
    MadagascarVertexColor,
    MADAGASCAR_OT_set_vertex_color,
    MADAGASCAR_PT_vertex_color,
    MADAGASCAR_PT_textures,
)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.madagascar_game_preview = BoolProperty(
        name="Game Preview",
        description="Show brightness and colours like the game: doubled vertex colours, and the "
        "Standard view transform instead of AgX. Display only, does not change the export",
        default=False,
        update=_game_preview_update,
    )
    bpy.types.Scene.madagascar_txd_path = StringProperty(name="TXD", subtype="FILE_PATH")
    bpy.types.Scene.madagascar_vertex_color = PointerProperty(type=MadagascarVertexColor)
    bpy.types.NODE_HT_header.append(draw_node_warning)


def unregister():
    bpy.types.NODE_HT_header.remove(draw_node_warning)
    del bpy.types.Scene.madagascar_vertex_color
    del bpy.types.Scene.madagascar_txd_path
    del bpy.types.Scene.madagascar_game_preview
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
