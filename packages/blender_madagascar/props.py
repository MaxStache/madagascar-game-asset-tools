"""Custom properties kept on objects and materials between import and export."""

import bpy
from bpy.props import (
    BoolProperty,
    EnumProperty,
    FloatProperty,
    FloatVectorProperty,
    IntProperty,
    IntVectorProperty,
    PointerProperty,
    StringProperty,
)

VARIANT_ITEMS = [
    ("Opaque", "Opaque", "Opaque render geometry"),
    ("Trans", "Trans", "Translucent render geometry"),
    ("Sky", "Sky", "Sky dome"),
    ("NoShadow", "NoShadow", "Render geometry that receives no shadows"),
    ("YonIgnore", "YonIgnore", "Render geometry drawn beyond the far clip"),
    ("Col", "Col", "Collision world"),
]

FILTER_ITEMS = [
    (str(i), name, "")
    for i, name in enumerate(
        (
            "None",
            "Nearest",
            "Linear",
            "Mip Nearest",
            "Mip Linear",
            "Linear Mip Nearest",
            "Linear Mip Linear",
        )
    )
]
ADDRESS_ITEMS = [
    (str(i), name, "")
    for i, name in enumerate(("None", "Wrap", "Mirror", "Clamp", "Border"))
]


class MadagascarWorldProps(bpy.types.PropertyGroup):
    is_bsp: BoolProperty(name="Is BSP World", default=False)
    is_overlay: BoolProperty(
        name="Sector Overlay",
        description="Display-only helper; never exported",
        default=False,
    )
    variant: EnumProperty(name="Variant", items=VARIANT_ITEMS, default="Opaque")
    source_name: StringProperty(
        name="File Name", description="File name the world is exported as"
    )
    source_path: StringProperty(name="Imported From", subtype="FILE_PATH")
    import_scale: FloatProperty(
        name="Import Scale",
        description="Object scale applied at import; divided out on export",
        default=0.01,
        min=1e-6,
    )
    # WorldTemplate as JSON (madformats.worldbuild.serialize)
    template_json: StringProperty(options={"HIDDEN"})
    # JSON list of weight-set keys; attribute rw_weight_<i> is key i
    weight_keys_json: StringProperty(options={"HIDDEN"}, default="[]")
    # stats of the imported file, for display
    info_sectors: IntProperty(name="Atomic Sectors")
    info_planes: IntProperty(name="Plane Sectors")


def _flag_prop(bit: int, name: str, desc: str):
    def get(self):
        return bool(self.tfb_flags & bit)

    def set(self, value):
        self.tfb_flags = (self.tfb_flags | bit) if value else (self.tfb_flags & ~bit)

    return BoolProperty(name=name, description=desc, get=get, set=set)


def _texture_name_update(self, context):
    from . import materials

    mat = self.id_data
    if isinstance(mat, bpy.types.Material):
        materials.refresh_texture_node(mat)


class MadagascarMaterialProps(bpy.types.PropertyGroup):
    is_rw: BoolProperty(name="RenderWare Material", default=False)
    # base64 of the RW_Material chunk as imported (keeps every plugin chunk)
    blob: StringProperty(options={"HIDDEN"})
    col_surface: IntProperty(
        name="Collision Surface",
        description="Collision surface id (triangle material index in Col BSPs); "
        "-1 for render materials",
        default=-1,
        min=-1,
        max=0xFFFF,
    )

    color: IntVectorProperty(
        name="Color", size=4, min=0, max=255, default=(255, 255, 255, 255)
    )
    ambient: FloatProperty(name="Ambient", default=1.0)
    specular: FloatProperty(name="Specular", default=1.0)
    diffuse: FloatProperty(name="Diffuse", default=1.0)

    textured: BoolProperty(name="Textured", default=False)
    texture_name: StringProperty(name="Texture", update=_texture_name_update)
    alpha_name: StringProperty(name="Alpha Texture")
    filter_mode: EnumProperty(name="Filter", items=FILTER_ITEMS, default="2")
    address_u: EnumProperty(name="Address U", items=ADDRESS_ITEMS, default="1")
    address_v: EnumProperty(name="Address V", items=ADDRESS_ITEMS, default="1")
    use_mips: BoolProperty(name="Use Mip Levels", default=True)

    has_tfb: BoolProperty(name="TFB Material", default=True)
    tfb_flags: IntProperty(name="TFB Flags", default=0x201, min=0)
    tfb_anim: _flag_prop(0x1, "Animation", "Per-frame animation (UV / flipbook / curves)")
    tfb_uv_transform: _flag_prop(0x2, "UV Transform", "UV scroll / wobble values are used")
    tfb_stencil: _flag_prop(0x400, "Stencil Write", "Writes into the stencil buffer")
    tfb_blend_mode: IntProperty(name="Blend Mode", default=0, min=0)
    tfb_alpha_ref: IntProperty(name="Alpha Test Ref", default=2, min=0, max=255)
    tfb_alpha_func: IntProperty(name="Alpha Test Func", default=8, min=0)
    tfb_uv_anim: FloatVectorProperty(
        name="UV Animation",
        size=8,
        description="uScroll, vScroll, uAmplitude, vAmplitude, uFrequency, "
        "vFrequency, uPhase, vPhase",
    )
    tfb_unknown_2d8: IntProperty(name="Unknown 0x2D8", default=0, min=0, max=255)
    info: StringProperty(name="Info")


def material_fields_from_props(p: MadagascarMaterialProps):
    from madformats.worldbuild.materials import MaterialFields

    return MaterialFields(
        color=tuple(p.color),
        ambient=p.ambient,
        specular=p.specular,
        diffuse=p.diffuse,
        textured=p.textured,
        texture_name=p.texture_name,
        alpha_name=p.alpha_name,
        filter_mode=int(p.filter_mode),
        address_u=int(p.address_u),
        address_v=int(p.address_v),
        use_mips=p.use_mips,
        has_tfb=p.has_tfb,
        tfb_flags=p.tfb_flags,
        tfb_blend_mode=p.tfb_blend_mode,
        tfb_alpha_ref=p.tfb_alpha_ref,
        tfb_alpha_func=p.tfb_alpha_func,
        tfb_uv_anim=tuple(p.tfb_uv_anim),
        tfb_unknown_2d8=p.tfb_unknown_2d8,
    )


def props_from_material_fields(p: MadagascarMaterialProps, f) -> None:
    p.color = f.color
    p.ambient, p.specular, p.diffuse = f.ambient, f.specular, f.diffuse
    p.textured = f.textured
    p.alpha_name = f.alpha_name
    p.filter_mode = str(min(f.filter_mode, len(FILTER_ITEMS) - 1))
    p.address_u = str(min(f.address_u, len(ADDRESS_ITEMS) - 1))
    p.address_v = str(min(f.address_v, len(ADDRESS_ITEMS) - 1))
    p.use_mips = f.use_mips
    p.has_tfb = f.has_tfb
    p.tfb_flags = f.tfb_flags
    p.tfb_blend_mode = f.tfb_blend_mode
    p.tfb_alpha_ref = f.tfb_alpha_ref
    p.tfb_alpha_func = f.tfb_alpha_func
    p.tfb_uv_anim = f.tfb_uv_anim
    p.tfb_unknown_2d8 = f.tfb_unknown_2d8
    p.info = ", ".join(f.info)
    p.texture_name = f.texture_name  # last: its update refreshes the node


classes = (MadagascarWorldProps, MadagascarMaterialProps)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Object.madagascar_bsp = PointerProperty(type=MadagascarWorldProps)
    bpy.types.Material.madagascar_rw = PointerProperty(type=MadagascarMaterialProps)


def unregister():
    del bpy.types.Material.madagascar_rw
    del bpy.types.Object.madagascar_bsp
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
