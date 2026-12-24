"""Madagascar (2005) RenderWare world BSP import / export for Blender.

The file format and the world builder (sectors, triangle strips, collision
trees) live in the bundled ``madformats`` wheel; this package is the Blender
side only.
"""

import bpy
from bpy.props import StringProperty

from . import (
    compat,  # noqa: F401  (typing.override on Python 3.11)
    export_bsp,
    import_bsp,
    islands,
    props,
    ui,
)


class MadagascarPreferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    extra_txd_paths: StringProperty(
        name="Extra TXD Paths",
        description="TXD files or folders searched after the level TXD, separated by ';'",
        default="",
    )

    def draw(self, context):
        self.layout.prop(self, "extra_txd_paths")


def menu_import(self, context):
    self.layout.operator(
        import_bsp.IMPORT_SCENE_OT_madagascar_bsp.bl_idname, text="Madagascar BSP (.bsp)"
    )


def menu_export(self, context):
    self.layout.operator(
        export_bsp.EXPORT_SCENE_OT_madagascar_bsp.bl_idname, text="Madagascar BSP (.bsp)"
    )


classes = (
    MadagascarPreferences,
    import_bsp.IMPORT_SCENE_OT_madagascar_bsp,
    export_bsp.EXPORT_SCENE_OT_madagascar_bsp,
    import_bsp.IO_FH_madagascar_bsp,
)


def register():
    props.register()
    for c in classes:
        bpy.utils.register_class(c)
    ui.register()
    islands.register()
    bpy.types.TOPBAR_MT_file_import.append(menu_import)
    bpy.types.TOPBAR_MT_file_export.append(menu_export)


def unregister():
    bpy.types.TOPBAR_MT_file_export.remove(menu_export)
    bpy.types.TOPBAR_MT_file_import.remove(menu_import)
    islands.unregister()
    ui.unregister()
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    props.unregister()
