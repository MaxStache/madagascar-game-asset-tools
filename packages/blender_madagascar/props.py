"""Custom properties kept on objects and materials between import and export."""

import math
import uuid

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


# The BSPs a part is merged into are kept as ID strings, not as object pointers: Ctrl+C
# copies everything an object points to, so pasting a part would paste its BSPs as well.
MERGE_FIELDS = {"merge_render": "part_of", "merge_col": "part_of_col"}  # field: old pointer


def merge_target(obj, field: str):
    """The BSP object `obj` is merged into (None: none, or it is not in this file)."""
    p = obj.madagascar_bsp
    old = getattr(p, MERGE_FIELDS[field])  # from a file saved before the ID strings
    if old is not None:
        return old
    uid, name = getattr(p, field + "_uid"), getattr(p, field + "_name")
    if not uid:
        return None

    def matches(o):
        return o != obj and o.madagascar_bsp.uid == uid and o.madagascar_bsp.is_bsp

    named = bpy.data.objects.get(name)
    if named is not None and matches(named):
        return named
    # renamed since. A duplicate of the BSP has the same ID: take the biggest real BSP
    found = [o for o in bpy.data.objects if o.type == "MESH" and matches(o)]
    return max(found, key=lambda o: (can_take_parts(o), len(o.data.polygons)), default=None)


def set_merge_target(obj, field: str, target) -> None:
    p = obj.madagascar_bsp
    if getattr(p, MERGE_FIELDS[field]) is not None:
        setattr(p, MERGE_FIELDS[field], None)
    if target is not None and not target.madagascar_bsp.uid:
        target.madagascar_bsp.uid = uuid.uuid4().hex
    setattr(p, field + "_uid", target.madagascar_bsp.uid if target is not None else "")
    setattr(p, field + "_name", target.name if target is not None else "")


def missing_targets(obj) -> list:
    """Names of BSPs this object should be merged into that are not in this file."""
    p = obj.madagascar_bsp
    return [
        getattr(p, f + "_name")
        for f in MERGE_FIELDS
        if getattr(p, f + "_uid") and merge_target(obj, f) is None
    ]


def targets_of(obj) -> list:
    """BSP objects this one is merged into on export (render and / or collision)."""
    out = []
    for field in MERGE_FIELDS if obj.type == "MESH" else ():
        target = merge_target(obj, field)
        if target is not None and target not in out:
            out.append(target)
    return out


def can_take_parts(obj) -> bool:
    p = obj.madagascar_bsp
    return (
        obj.type == "MESH"
        and p.is_bsp
        and not p.is_overlay
        and not p.merge_render_uid
        and p.part_of is None
    )


def layer_of(mat) -> int:
    """Texture layer a material is for: 0 = base, 1 and 2 = blended over it."""
    p = mat.madagascar_rw if mat is not None else None
    return p.tfb_unknown_2d8 if p is not None and p.is_rw and p.has_tfb else 0


def _merge_prop(field: str, **kwargs):
    """Text field that shows and picks the BSP by its current name."""

    def allowed(obj, target):
        is_col = target.madagascar_bsp.variant == "Col"
        return target != obj and can_take_parts(target) and is_col == (field == "merge_col")

    def get(self):
        target = merge_target(self.id_data, field)
        return target.name if target is not None else getattr(self, field + "_name")

    def set_(self, name):
        target = bpy.data.objects.get(name)
        if not name:
            set_merge_target(self.id_data, field, None)
        elif target is not None and allowed(self.id_data, target):
            set_merge_target(self.id_data, field, target)

    def search(self, context, edit_text):
        text = edit_text.lower()
        return [
            o.name
            for o in context.scene.objects
            if text in o.name.lower() and allowed(self.id_data, o)
        ]

    return StringProperty(get=get, set=set_, search=search, update=_edit_selected(field), **kwargs)


@bpy.app.handlers.persistent
def convert_old_targets(*_args) -> None:
    """Files saved with object pointers: turn them into ID strings."""
    for o in bpy.data.objects:
        if o.library is None:
            for field, old in MERGE_FIELDS.items():
                target = getattr(o.madagascar_bsp, old)
                if target is not None:
                    set_merge_target(o, field, target)


_setting_flag = False  # a flag writes its bit: only that bit spreads to other objects


def _flag_prop(bit: int, name: str, desc: str, field: str = "tfb_flags", **kwargs):
    """Checkbox for one bit of the int property ``field``."""

    def get(self):
        return bool(max(getattr(self, field), 0) & bit)

    def set(self, value):
        global _setting_flag
        flags = max(getattr(self, field), 0)
        _setting_flag = True
        try:
            setattr(self, field, (flags | bit) if value else (flags & ~bit))
        finally:
            _setting_flag = False

    return BoolProperty(name=name, description=desc, get=get, set=set, **kwargs)


# Low byte of a Col triangle's material index: independent flags, read by the
# game on the level's collision world only
COL_FLAGS = {
    "col_face_trigger": (
        0x01,
        "Face Trigger",
        "Actors moving into this face get the script message 'hit face trigger'",
    ),
    "col_ledge": (
        0x20,
        "Ledge",
        "Wall below a ledge: a falling actor touching it can get the script message "
        "'ledge nearby', if there is a flat top above",
    ),
    "col_no_camera": (
        0x10,
        "Camera Passes Through",
        "Not solid for the camera. Actors still collide with it",
    ),
    "col_no_actors": (
        0x04,
        "Actors Pass Through",
        "Not solid for actors: they walk and fall through it, and it sends no messages. "
        "The camera still collides with it. Not used by any level of the game",
    ),
}


def col_flag_prop(flag: str, field: str, **kwargs):
    return _flag_prop(*COL_FLAGS[flag], field, **kwargs)


# Flags of single faces of an object that is merged into a collision BSP: INT face
# attribute, flags + 1 (0: those of the object). Its materials are for the render BSP.
FACE_FLAGS = "madagascar_collision"


def _solid_in_edit_mode(obj) -> list:
    """The objects in Edit Mode that are merged into a collision BSP."""
    others = bpy.context.objects_in_mode_unique_data or []
    return [o for o in {obj, *others} if o.mode == "EDIT" and merge_target(o, "merge_col")]


def face_flags(obj, face, layer) -> int:
    """Collision flags of a BMesh face; ``layer``: of FACE_FLAGS, or None."""
    if layer is not None and face[layer] > 0:
        return face[layer] - 1
    slots, own = obj.material_slots, -1
    if face.material_index < len(slots) and slots[face.material_index].material is not None:
        own = slots[face.material_index].material.madagascar_rw.col_surface
    return own if own >= 0 else obj.madagascar_bsp.part_surface


def _face_flag_prop(flag: str):
    """Checkbox for one flag of the selected faces. Shows that of the active face."""
    import bmesh

    bit, name, desc = COL_FLAGS[flag]

    def get(self):
        obj = self.id_data
        if obj.mode != "EDIT" or not obj.data.total_face_sel:
            return False
        bm = bmesh.from_edit_mesh(obj.data)
        face = bm.faces.active
        if face is None or not face.select:
            face = next((f for f in bm.faces if f.select), None)
        if face is None:
            return False
        return bool(face_flags(obj, face, bm.faces.layers.int.get(FACE_FLAGS)) & bit)

    def set(self, value):
        for obj in _solid_in_edit_mode(self.id_data):
            bm = bmesh.from_edit_mesh(obj.data)
            layer = bm.faces.layers.int.get(FACE_FLAGS) or bm.faces.layers.int.new(FACE_FLAGS)
            for face in bm.faces:
                if face.select:
                    flags = face_flags(obj, face, layer)
                    face[layer] = ((flags | bit) if value else (flags & ~bit)) + 1
            bmesh.update_edit_mesh(obj.data, loop_triangles=False, destructive=False)

    return BoolProperty(name=name, description=desc, get=get, set=set)


def _edit_selected(name: str):
    """Update callback: editing the active object edits the other selected ones too."""

    def update(self, context):
        if _setting_flag:
            return
        obj = self.id_data
        # writes to the others end up here as well and stop at this check
        if obj != context.view_layer.objects.active or not obj.select_get():
            return
        value = getattr(self, name)
        target = merge_target(obj, name) if name in MERGE_FIELDS else None
        for o in context.selected_objects:
            if o == obj or o == target or o.type != "MESH":
                continue
            p = o.madagascar_bsp
            # a BSP is no part, unless it is a piece separated from the chosen one
            piece = (
                target is not None
                and p.source_name == target.madagascar_bsp.source_name
            )
            if p.is_overlay or (can_take_parts(o) and not targets_of(o) and not piece):
                continue
            if getattr(p, name) != value:
                setattr(p, name, value)

    return update


class MadagascarWorldProps(bpy.types.PropertyGroup):
    merge_render: _merge_prop(
        "merge_render",
        name="Render",
        description="Merge this object into that BSP when exporting. The object itself stays separate",
    )
    merge_col: _merge_prop(
        "merge_col",
        name="Collision",
        description="Also make this object solid: merge it into that collision BSP when exporting",
    )
    uid: StringProperty(options={"HIDDEN"})  # of a BSP that has parts
    merge_render_uid: StringProperty(options={"HIDDEN"})
    merge_render_name: StringProperty(options={"HIDDEN"})
    merge_col_uid: StringProperty(options={"HIDDEN"})
    merge_col_name: StringProperty(options={"HIDDEN"})
    # only read from older files, see convert_old_targets
    part_of: PointerProperty(type=bpy.types.Object, options={"HIDDEN"})
    part_of_col: PointerProperty(type=bpy.types.Object, options={"HIDDEN"})
    part_surface: IntProperty(
        name="Collision Flags",
        description="All collision flags of this object as one number (0: plain solid). "
        "Faces with a COL_<flags> material keep their own",
        default=0,
        min=0,
        max=0xFFFF,
        update=_edit_selected("part_surface"),
    )
    col_face_trigger: col_flag_prop(
        "col_face_trigger", "part_surface", update=_edit_selected("col_face_trigger")
    )
    col_ledge: col_flag_prop(
        "col_ledge", "part_surface", update=_edit_selected("col_ledge")
    )
    col_no_camera: col_flag_prop(
        "col_no_camera", "part_surface", update=_edit_selected("col_no_camera")
    )
    col_no_actors: col_flag_prop(
        "col_no_actors", "part_surface", update=_edit_selected("col_no_actors")
    )
    face_face_trigger: _face_flag_prop("col_face_trigger")
    face_ledge: _face_flag_prop("col_ledge")
    face_no_camera: _face_flag_prop("col_no_camera")
    face_no_actors: _face_flag_prop("col_no_actors")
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


def _texture_name_update(self, context):
    from . import materials

    mat = self.id_data
    if isinstance(mat, bpy.types.Material):
        materials.refresh_texture_node(mat)


def _search_textures(self, context, edit_text):
    from . import textures

    return [n for n in textures.texture_names() if edit_text.lower() in n.lower()]


_loading = False  # props are being filled by the importer, which builds the nodes itself


def _preview_update(self, context):
    from . import materials

    mat = self.id_data
    if not _loading and self.is_rw and isinstance(mat, bpy.types.Material):
        materials.rebuild_preview(mat)


# Values the original levels use: scroll U V, sway U V, frequency U V, phase U V
MOTION_PRESETS = {
    "DRIFT": ("Slow Drift", (0.05, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)),
    "FALL": ("Waterfall", (0.0, 1.1, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)),
    "RIPPLE": ("Ripple", (0.0, 0.0, 0.0, 0.5, 1.0, 1.0, 0.0, 1.5708)),
    "CIRCLE": ("Slow Circle", (0.0, 0.0, 1.0, 1.0, 0.1, 0.1, 0.0, 1.57)),
    "CAUSTICS": ("Water Surface", (0.01, 0.01, 0.02, 0.05, 0.05, 0.1, 0.87, 0.5)),
}


def _motion_get(self):
    return self.tfb_flags & 0x3 == 0x3


def _motion_set(self, on):
    # the game needs both bits; the first one also runs other animations, so it stays on
    self.tfb_flags = (self.tfb_flags | 0x3) if on else (self.tfb_flags & ~0x2)


def _uv_pair(first: int, **kwargs):
    """Two of the eight stored UV animation values as one U / V property."""

    def get(self):
        return self.tfb_uv_anim[first : first + 2]

    def set_(self, value):
        anim = list(self.tfb_uv_anim)
        anim[first : first + 2] = value
        if first == 2:  # new sway: without a frequency it would only shift the texture
            for axis in range(2):
                if value[axis] and not self.tfb_uv_anim[2 + axis] and not anim[4 + axis]:
                    anim[4 + axis] = 1.0
        self.tfb_uv_anim = anim

    return FloatVectorProperty(size=2, get=get, set=set_, precision=3, **kwargs)


def _cycle_get(self):
    return [2 * math.pi / abs(f) if f else 0.0 for f in self.tfb_uv_anim[4:6]]


def _cycle_set(self, value):
    old, anim = _cycle_get(self), list(self.tfb_uv_anim)
    for axis in range(2):  # rounding must not change the value of the other axis
        if value[axis] != old[axis]:
            anim[4 + axis] = 2 * math.pi / value[axis] if value[axis] > 0 else 0.0
    self.tfb_uv_anim = anim


class MadagascarMaterialProps(bpy.types.PropertyGroup):
    is_rw: BoolProperty(name="RenderWare Material", default=False)
    # base64 of the RW_Material chunk as imported (keeps every plugin chunk)
    blob: StringProperty(options={"HIDDEN"})
    col_surface: IntProperty(
        name="Collision Flags",
        description="All collision flags as one number (triangle material index in Col BSPs); "
        "-1 for render materials",
        default=-1,
        min=-1,
        max=0xFFFF,
    )
    col_face_trigger: col_flag_prop("col_face_trigger", "col_surface")
    col_ledge: col_flag_prop("col_ledge", "col_surface")
    col_no_camera: col_flag_prop("col_no_camera", "col_surface")
    col_no_actors: col_flag_prop("col_no_actors", "col_surface")

    color: IntVectorProperty(
        name="Color", size=4, min=0, max=255, default=(255, 255, 255, 255), update=_preview_update
    )
    # the same value for the UI: a colour picker needs a float property
    color_picker: FloatVectorProperty(
        name="Color",
        description="Multiplied with the texture and the vertex colours. A is the opacity",
        subtype="COLOR_GAMMA",
        size=4,
        min=0.0,
        max=1.0,
        get=lambda self: [v / 255.0 for v in self.color],
        set=lambda self, value: setattr(self, "color", [round(v * 255.0) for v in value]),
    )
    ambient: FloatProperty(name="Ambient", default=1.0)
    specular: FloatProperty(name="Specular", default=1.0)
    diffuse: FloatProperty(name="Diffuse", default=1.0)

    textured: BoolProperty(name="Textured", default=False, update=_preview_update)
    texture_name: StringProperty(
        name="Texture",
        description="Texture name in the level's TXD. Suggests the textures loaded in this file",
        update=_texture_name_update,
        search=_search_textures,
    )
    alpha_name: StringProperty(name="Alpha Texture")
    filter_mode: EnumProperty(name="Filter", items=FILTER_ITEMS, default="2", update=_preview_update)
    address_u: EnumProperty(name="Address U", items=ADDRESS_ITEMS, default="1", update=_preview_update)
    address_v: EnumProperty(name="Address V", items=ADDRESS_ITEMS, default="1", update=_preview_update)
    use_mips: BoolProperty(name="Use Mip Levels", default=True)

    has_tfb: BoolProperty(name="TFB Material", default=True, update=_preview_update)
    tfb_flags: IntProperty(name="TFB Flags", default=0x201, min=0, update=_preview_update)
    tfb_stencil: _flag_prop(0x400, "Stencil Write", "Writes into the stencil buffer")
    tfb_blend_mode: IntProperty(name="Blend Mode", default=0, min=0, update=_preview_update)
    tfb_alpha_ref: IntProperty(name="Alpha Test Ref", default=2, min=0, max=255, update=_preview_update)
    tfb_alpha_func: IntProperty(name="Alpha Test Func", default=8, min=0, update=_preview_update)
    tfb_uv_anim: FloatVectorProperty(
        name="UV Animation",
        size=8,
        description="uScroll, vScroll, uAmplitude, vAmplitude, uFrequency, "
        "vFrequency, uPhase, vPhase",
        update=_preview_update,
    )
    # the same values in units one can think in. Game.exe FUN_0045e4f0, t in seconds:
    # offset = t * scroll + sin(t * frequency + phase) * amplitude
    motion: BoolProperty(
        name="Moving Texture",
        description="Slide or sway the texture over the surface, for water, clouds or lava",
        get=_motion_get,
        set=_motion_set,
    )
    motion_scroll: _uv_pair(
        0,
        name="Scroll",
        description="Constant movement in texture widths / heights per second. "
        "Positive: U moves the picture left, V moves it down",
        step=1,
    )
    motion_sway: _uv_pair(
        2,
        name="Sway",
        description="How far the texture swings back and forth, in texture widths / heights",
        step=1,
    )
    motion_cycle: FloatVectorProperty(
        name="Sway Time",
        description="Seconds for one swing there and back. 0: no swinging",
        size=2,
        min=0.0,
        precision=2,
        step=10,
        get=_cycle_get,
        set=_cycle_set,
    )
    motion_phase: _uv_pair(
        6,
        name="Sway Start",
        description="Where in the swing it starts. U and V 90 degrees apart, with the same "
        "sway and time, move the texture in a circle",
        unit="ROTATION",
        step=100,
    )
    # keeps its old name: saved files have the value under it
    tfb_unknown_2d8: IntProperty(
        name="Layer Number",
        description="Position in a layered material: 0 for the base, 1 and up for the textures "
        "blended over it",
        default=0,
        min=0,
        max=255,
    )
    info: StringProperty(name="Info")
    # used by a blended copy lying exactly on other faces (terrain layers)
    is_layer: BoolProperty(options={"HIDDEN"}, default=False)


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
    global _loading
    _loading = True
    try:
        _fill_props(p, f)
    finally:
        _loading = False


def _fill_props(p: MadagascarMaterialProps, f) -> None:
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
    bpy.app.handlers.load_post.append(convert_old_targets)
    # for the file that is open now: bpy.data is not available during register
    bpy.app.timers.register(convert_old_targets, first_interval=0.1)


def unregister():
    if bpy.app.timers.is_registered(convert_old_targets):
        bpy.app.timers.unregister(convert_old_targets)
    bpy.app.handlers.load_post.remove(convert_old_targets)
    del bpy.types.Material.madagascar_rw
    del bpy.types.Object.madagascar_bsp
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
