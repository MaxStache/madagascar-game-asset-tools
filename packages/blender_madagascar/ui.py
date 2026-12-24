"""Panels and helper operators."""

import json

import bpy
from bpy.props import IntProperty

from . import materials
from .props import VARIANT_ITEMS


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
        if p.variant == "Col":
            layout.separator()
            layout.label(text="Collision surfaces")
            row = layout.row(align=True)
            row.operator(MADAGASCAR_OT_col_surface.bl_idname, text="Assign Surface to Selection")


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
            layout.prop(p, "col_surface")
            layout.label(text="Collision surface material (triangle surface id)")
            return
        if not p.is_rw:
            layout.prop(p, "is_rw", text="Use RW Settings")
            layout.label(text="Off: exported with the texture of the first image node")
            return
        if p.info:
            layout.label(text=p.info, icon="INFO")
        col = layout.column()
        col.prop(p, "color")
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
        sub.operator(MADAGASCAR_OT_rebuild_nodes.bl_idname, icon="NODETREE")
        col.separator()
        col.prop(p, "has_tfb")
        sub = col.column()
        sub.enabled = p.has_tfb
        sub.prop(p, "tfb_flags")
        row = sub.row(align=True)
        row.prop(p, "tfb_anim")
        row.prop(p, "tfb_uv_transform")
        row.prop(p, "tfb_stencil")
        sub.prop(p, "tfb_blend_mode")
        row = sub.row(align=True)
        row.prop(p, "tfb_alpha_ref")
        row.prop(p, "tfb_alpha_func")
        if p.tfb_uv_transform:
            sub.prop(p, "tfb_uv_anim")
        sub.prop(p, "tfb_unknown_2d8")


class MADAGASCAR_OT_col_surface(bpy.types.Operator):
    """Assign a collision surface id (COL_<id> material) to the selected faces"""

    bl_idname = "madagascar.col_surface"
    bl_label = "Assign Collision Surface"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    surface: IntProperty(name="Surface ID", default=0, min=0, max=0xFFFF)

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


classes = (
    MADAGASCAR_PT_world,
    MADAGASCAR_PT_material,
    MADAGASCAR_OT_col_surface,
    MADAGASCAR_OT_rebuild_nodes,
    MADAGASCAR_OT_rebuild_all_previews,
    MADAGASCAR_OT_mark_bsp,
)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
