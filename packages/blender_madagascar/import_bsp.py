"""File > Import > Madagascar BSP."""

import json
import time
from pathlib import Path

import bpy
import numpy as np
from bpy.props import BoolProperty, CollectionProperty, FloatProperty, StringProperty
from bpy_extras.io_utils import ImportHelper

from . import bpy_convert, ground, islands, materials, textures


def _prefs(context):
    addon = context.preferences.addons.get(__package__)
    return addon.preferences if addon else None


def _collection(name: str, parent):
    coll = bpy.data.collections.get(name)
    if coll is None:
        coll = bpy.data.collections.new(name)
    if coll.name not in parent.children:
        parent.children.link(coll)
    return coll


def level_name(path: Path) -> str:
    return path.parent.name or path.stem


def sector_overlay(name: str, world, parent_obj, coll):
    """Wire boxes of the atomic sectors (display only, never exported)."""
    from madformats.worldbuild.corners import rw_to_zup

    boxes = []
    for s in world.collect_atomic_sectors():
        if not s.struct.triangles:
            continue
        lo, hi = s.struct.boxInf, s.struct.boxSup
        boxes.append(((lo.x, lo.y, lo.z), (hi.x, hi.y, hi.z)))
    corners = []
    edges = []
    for i, (lo, hi) in enumerate(boxes):
        base = 8 * i
        for c in range(8):
            corners.append(
                (hi[0] if c & 1 else lo[0], hi[1] if c & 2 else lo[1], hi[2] if c & 4 else lo[2])
            )
        for a in range(8):
            for bit in (1, 2, 4):
                if not a & bit:
                    edges.append((base + a, base + (a | bit)))
    me = bpy.data.meshes.new(name)
    if corners:
        me.from_pydata(rw_to_zup(np.asarray(corners, np.float32)).tolist(), edges, [])
    obj = bpy.data.objects.new(name, me)
    obj.madagascar_bsp.is_overlay = True
    obj.display_type = "WIRE"
    obj.hide_render = True
    obj.hide_select = True
    coll.objects.link(obj)
    obj.parent = parent_obj
    return obj


def import_bsp_file(
    context,
    path: Path,
    *,
    scale: float = 0.01,
    weld: bool = True,
    load_textures: bool = True,
    overlay: bool = False,
    merge_layers: bool = True,
    extra_txd: str = "",
    library_cache: dict | None = None,
    material_cache: dict | None = None,
):
    from madformats.bsp import load_bsp
    from madformats.worldbuild import variant_from_name, world_to_mesh
    from madformats.worldbuild.serialize import template_to_json

    world = load_bsp(path)
    wm, template = world_to_mesh(world, weld=weld)
    variant = variant_from_name(path.name) or ("Col" if template.is_collision else "Opaque")

    # materials -> slots
    slots: list = []
    if template.is_collision:
        surfaces = sorted(set(wm.tri_material.tolist()))
        slot_of = {sid: i for i, sid in enumerate(surfaces)}
        tri_slot = np.array([slot_of[x] for x in wm.tri_material.tolist()], np.int32) if surfaces else np.zeros(0, np.int32)
        slots = [materials.collision_material(sid) for sid in surfaces]
    else:
        library = None
        if load_textures:
            txds = textures.find_txds(path, extra_txd)
            key = tuple(str(p) for p in txds)
            if library_cache is not None and key in library_cache:
                library = library_cache[key]
            else:
                library = textures.TextureLibrary(txds)
                if library_cache is not None:
                    library_cache[key] = library
        cache = material_cache if material_cache is not None else {}
        for m in world.material_list.materials:
            slots.append(materials.render_material(m, template.stamp, library, cache))
        tri_slot = wm.tri_material.astype(np.int32)

    weight_keys = list(template.weight_order) + sorted(
        k for k in wm.weights if k not in template.weight_order
    )
    name = path.stem
    me = bpy_convert.mesh_from_world(name, wm, tri_slot, weight_keys)
    for mat in slots:
        me.materials.append(mat)

    obj = bpy.data.objects.new(name, me)
    p = obj.madagascar_bsp
    p.is_bsp = True
    p.variant = variant
    p.source_name = path.name
    p.source_path = str(path)
    p.import_scale = scale
    p.template_json = template_to_json(template)
    p.weight_keys_json = json.dumps([list(k) for k in weight_keys])
    p.info_sectors = world.struct.numAtomicSectors
    p.info_planes = world.struct.numPlaneSectors
    obj.scale = (scale, scale, scale)
    if variant == "Col":
        obj.display_type = "SOLID"
        obj.color = (1, 1, 1, 0.6)

    root = context.scene.collection
    level = _collection(level_name(path), root)
    sub = _collection(f"{level.name} {variant}", level)
    sub.objects.link(obj)
    if variant != "Col":
        islands.mark_layer_materials(obj)
        if merge_layers:
            ground.merge(me)  # the caller updates the materials with ground.refresh()
    if overlay:
        sector_overlay(f"{name} sectors", world, obj, sub)
    return obj


def _layer_collection(layer, name):
    if layer.collection.name == name:
        return layer
    for child in layer.children:
        found = _layer_collection(child, name)
        if found is not None:
            return found
    return None


def setup_view(context, objects) -> None:
    """Make a freshly imported level readable: textured solid shading, far
    enough clipping, and collision / sky hidden when render geometry is there."""
    variants = {o.madagascar_bsp.variant for o in objects}
    if variants - {"Col", "Sky"}:
        for o in objects:
            if o.madagascar_bsp.variant in ("Col", "Sky"):
                for coll in o.users_collection:
                    lc = _layer_collection(context.view_layer.layer_collection, coll.name)
                    if lc is not None:
                        lc.hide_viewport = True
    size = 0.0
    for o in objects:
        if o.madagascar_bsp.variant != "Sky":
            size = max(size, max(o.dimensions))
    screen = context.screen
    if screen is None:
        return
    for area in screen.areas:
        if area.type != "VIEW_3D":
            continue
        for space in area.spaces:
            if space.type == "VIEW_3D":
                if space.shading.type == "SOLID":
                    space.shading.color_type = "TEXTURE"
                space.clip_end = max(space.clip_end, size * 4.0)
                space.clip_start = max(space.clip_start, space.clip_end / 1e5)


class IMPORT_SCENE_OT_madagascar_bsp(bpy.types.Operator, ImportHelper):
    """Import Madagascar (2005) RenderWare world BSPs (render and collision)"""

    bl_idname = "import_scene.madagascar_bsp"
    bl_label = "Import Madagascar BSP"
    bl_options = {"REGISTER", "UNDO", "PRESET"}  # noqa: RUF012

    filename_ext = ".bsp"
    filter_glob: StringProperty(default="*.bsp", options={"HIDDEN"})
    files: CollectionProperty(type=bpy.types.OperatorFileListElement, options={"HIDDEN", "SKIP_SAVE"})
    directory: StringProperty(subtype="DIR_PATH", options={"HIDDEN", "SKIP_SAVE"})

    scale: FloatProperty(
        name="Scale",
        description="Object scale (RW units are centimetre-like; 0.01 gives metres)",
        default=0.01,
        min=1e-6,
        soft_max=1.0,
    )
    weld: BoolProperty(
        name="Weld Sector Seams",
        description="Merge vertices that are identical in every attribute "
        "(position, colour, UV, weights)",
        default=True,
    )
    merge_layers: BoolProperty(
        name="One Mesh for Layers",
        description="Merge the stacked copies of blended ground textures into one mesh that is "
        "easy to edit. The export makes the copies again",
        default=True,
    )
    load_textures: BoolProperty(
        name="Load Textures",
        description="Decode textures from the level TXD next to the BSP and pack them",
        default=True,
    )
    extra_txd: StringProperty(
        name="Extra TXDs",
        description="More TXD files or folders, separated by ';' (searched after the level TXD)",
        default="",
    )
    setup_viewport: BoolProperty(
        name="Set Up Viewport",
        description="Textured solid shading, longer clip distance, frame the largest island, hide Col/Sky "
        "collections when render geometry is imported too",
        default=True,
    )
    sector_overlay: BoolProperty(
        name="Sector Bounds Overlay",
        description="Add a wire object showing the original atomic sectors (not exported)",
        default=False,
    )

    def invoke(self, context, event):
        prefs = _prefs(context)
        if prefs is not None and not self.extra_txd:
            self.extra_txd = prefs.extra_txd_paths
        return super().invoke(context, event)

    def execute(self, context):
        folder = Path(self.directory) if self.directory else Path(self.filepath).parent
        names = [f.name for f in self.files if f.name] or [Path(self.filepath).name]
        paths = [folder / n for n in names]
        lib_cache, mat_cache = {}, {}
        wm = context.window_manager
        wm.progress_begin(0, len(paths))
        imported = []
        t0 = time.perf_counter()
        try:
            for i, path in enumerate(paths):
                wm.progress_update(i)
                try:
                    obj = import_bsp_file(
                        context,
                        path,
                        scale=self.scale,
                        weld=self.weld,
                        load_textures=self.load_textures,
                        overlay=self.sector_overlay,
                        merge_layers=self.merge_layers,
                        extra_txd=self.extra_txd,
                        library_cache=lib_cache,
                        material_cache=mat_cache,
                    )
                    imported.append(obj)
                except Exception as exc:  # noqa: BLE001
                    import traceback

                    traceback.print_exc()
                    self.report({"ERROR"}, f"{path.name}: {exc}")
        finally:
            wm.progress_end()
        if not imported:
            return {"CANCELLED"}
        ground.refresh()
        for o in context.view_layer.objects:
            o.select_set(False)
        for o in imported:
            if o.name in context.view_layer.objects:
                o.select_set(True)
        context.view_layer.objects.active = imported[-1]
        if self.setup_viewport:
            context.view_layer.update()
            setup_view(context, imported)
        if context.mode == "OBJECT":
            islands.scan(context)
            if self.setup_viewport:
                islands.frame_largest(context)
        self.report(
            {"INFO"},
            f"Imported {len(imported)} BSP(s) in {time.perf_counter() - t0:.1f}s",
        )
        return {"FINISHED"}


class IMPORT_SCENE_OT_madagascar_txd(bpy.types.Operator, ImportHelper):
    """Load the textures of a TXD. Textures already in this file are updated everywhere, new ones
    can be picked in the RenderWare Material panel"""

    bl_idname = "import_scene.madagascar_txd"
    bl_label = "Import Madagascar TXD"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    filename_ext = ".txd"
    filter_glob: StringProperty(default="*.txd", options={"HIDDEN"})

    def invoke(self, context, event):
        if context.scene.madagascar_txd_path:
            self.filepath = context.scene.madagascar_txd_path
        return super().invoke(context, event)

    def execute(self, context):
        path = Path(bpy.path.abspath(self.filepath))
        try:
            updated, added, failed = textures.import_txd(path)
        except Exception as exc:  # noqa: BLE001
            self.report({"ERROR"}, f"Could not read {path.name}: {exc}")
            return {"CANCELLED"}
        # materials whose texture was missing, or got another image by hand
        for mat in bpy.data.materials:
            if mat.madagascar_rw.is_rw and mat.madagascar_rw.textured:
                materials.refresh_texture_node(mat)
        context.scene.madagascar_txd_path = str(path)
        if failed:
            self.report({"WARNING"}, f"{len(failed)} texture(s) not readable: {', '.join(failed[:5])}")
        self.report({"INFO"}, f"{path.name}: {updated} texture(s) updated, {added} new")
        return {"FINISHED"}


class IO_FH_madagascar_bsp(bpy.types.FileHandler):
    """Drag and drop .bsp files into the viewport."""

    bl_idname = "IO_FH_madagascar_bsp"
    bl_label = "Madagascar BSP"
    bl_import_operator = "import_scene.madagascar_bsp"
    bl_export_operator = "export_scene.madagascar_bsp"
    bl_file_extensions = ".bsp"

    @classmethod
    def poll_drop(cls, context):
        return context.area is not None and context.area.type == "VIEW_3D"
