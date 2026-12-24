"""File > Export > Madagascar BSP."""

import time
from pathlib import Path

import bpy
import numpy as np
from bpy.props import (
    BoolProperty,
    EnumProperty,
    FloatProperty,
    IntProperty,
    StringProperty,
)
from bpy_extras.io_utils import ExportHelper

from . import bpy_convert, islands, materials
from .props import material_fields_from_props


def bsp_objects(context, selected_only: bool):
    pool = context.selected_objects if selected_only else context.scene.objects
    return [
        o
        for o in pool
        if o.type == "MESH" and o.madagascar_bsp.is_bsp and not o.madagascar_bsp.is_overlay
    ]


def _template_for(obj, context):
    from madformats.worldbuild.serialize import template_from_json

    text = obj.madagascar_bsp.template_json
    donor = None
    if not text:
        same = [
            o
            for o in context.scene.objects
            if o.madagascar_bsp.template_json and o.madagascar_bsp.variant == obj.madagascar_bsp.variant
        ]
        donor = same[0] if same else None
        if donor is None:
            raise RuntimeError(
                f"{obj.name}: no world data stored; import a {obj.madagascar_bsp.variant} "
                "BSP into this file first (its settings are used as a template)"
            )
        text = donor.madagascar_bsp.template_json
    return template_from_json(text), donor


def _image_name_from_nodes(mat) -> str:
    if mat.node_tree is not None:
        node = mat.node_tree.nodes.get(materials.TEX_NODE)
        nodes = [node] if node else [n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE"]
        for n in nodes:
            if n.image is not None:
                return n.image.get(materials.textures.IMAGE_TAG) or Path(n.image.name).stem
    return ""


def build_material_list(obj, template, stamp, warnings):
    """RW materials in slot order, from the Blender materials' RW data."""
    from madformats.worldbuild.materials import (
        apply_material_fields,
        default_material,
        material_fields,
    )
    from madformats.worldbuild.serialize import material_from_b64

    originals = template.material_list.materials
    prototype = next((m for m in originals if m.texture is not None), originals[0] if originals else None)
    out = []
    for slot in obj.material_slots:
        mat = slot.material
        if mat is None:
            out.append(default_material(prototype))
            continue
        p = mat.madagascar_rw
        if p.is_rw and p.blob:
            rw = material_from_b64(p.blob)
            out.append(apply_material_fields(rw, material_fields_from_props(p), prototype))
            continue
        # a material made in Blender: start from the prototype's plugin layout
        rw = default_material(prototype)
        f = material_fields(rw)
        name = p.texture_name if p.is_rw else _image_name_from_nodes(mat)
        if p.is_rw:
            f = material_fields_from_props(p)
        else:
            c = mat.diffuse_color
            f.color = tuple(round(max(0.0, min(1.0, v)) * 255) for v in c)
        f.textured, f.texture_name = bool(name), name
        if p.col_surface >= 0:
            warnings.append(f"{obj.name}: collision material {mat.name} used in a render world")
        out.append(apply_material_fields(rw, f, prototype))
        if not name:
            warnings.append(f"{obj.name}: material {mat.name} has no texture")
    if not out:
        out.append(default_material(prototype))
    return out


def export_object(context, obj, out_path: Path, *, options) -> tuple[list[str], str]:
    from madformats.bsp import save_bsp
    from madformats.worldbuild import BuildParams, mesh_to_world
    from madformats.worldbuild.validate import validate_world

    t0 = time.perf_counter()
    warnings: list[str] = []
    p = obj.madagascar_bsp
    template, donor = _template_for(obj, context)
    if donor is not None:
        warnings.append(f"{obj.name}: world settings taken from {donor.name}")
    collision = template.is_collision

    # material slot -> triangle material value
    if collision:
        values = []
        for slot in obj.material_slots:
            sid = materials.surface_of(slot.material)
            if sid is None:
                warnings.append(
                    f"{obj.name}: slot material {slot.material.name if slot.material else '(empty)'} "
                    "is not a COL_<id> surface; surface 0 used"
                )
                sid = 0
            values.append(sid)
    else:
        mats = build_material_list(obj, template, template.stamp, warnings)
        template.material_list.materials = mats
        template.material_list.struct.materialIndices = [-1] * len(mats)
        template.material_list.struct.material_count = len(mats)
        values = list(range(len(mats)))

    # coordinates: exact local coords unless the object was moved / rotated
    s = p.import_scale
    mw = np.array(obj.matrix_world, dtype=np.float64)
    expected = np.diag([s, s, s, 1.0])
    transform = None if np.array_equal(mw, expected) else np.diag([1 / s, 1 / s, 1 / s, 1.0]) @ mw

    eval_obj = obj
    island_view = obj.modifiers.get(islands.MODIFIER)  # display only: export the whole world
    island_shown = island_view is not None and island_view.show_viewport
    if options["apply_modifiers"]:
        if island_shown:
            island_view.show_viewport = False
        eval_obj = obj.evaluated_get(context.evaluated_depsgraph_get())
    me = eval_obj.to_mesh() if options["apply_modifiers"] else obj.data
    try:
        flags = template.world_flags
        wm = bpy_convert.world_mesh_from_bpy(
            me,
            np.asarray(values, np.int64),
            bpy_convert.weight_keys_of(obj),
            want_colors=flags.preLit,
            want_uvs=(flags.textured or flags.textured2 or flags.numTexCoordSets > 0) and not collision,
            transform=transform,
        )
    finally:
        if options["apply_modifiers"]:
            eval_obj.to_mesh_clear()
        if island_shown:
            island_view.show_viewport = True

    params = BuildParams.defaults_for(p.variant)
    if options["max_polygons"] > 0:
        params.max_polygons = options["max_polygons"]
    if options["max_sector_size"] > 0:
        params.max_sector_size = options["max_sector_size"] / s if options["size_in_blender_units"] else options["max_sector_size"]
    tristrip = {"AUTO": None, "ON": True, "OFF": False}[options["tristrip"]]

    wmgr = context.window_manager

    def progress(done, total):
        wmgr.progress_update(done / max(total, 1) * 100.0)

    world, report = mesh_to_world(wm, template, params, tristrip=tristrip, progress=progress)
    warnings += report.warnings
    if options["validate"]:
        problems = validate_world(world, collision)
        if problems:
            raise RuntimeError(
                f"{obj.name}: built world failed validation ({len(problems)} problems): "
                + "; ".join(problems[:5])
            )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    save_bsp(world, out_path)
    st = report.tree
    summary = (
        f"{out_path.name}: {report.num_triangles} tris, {report.num_vertices} verts, "
        f"{report.num_sectors} sectors (depth {st.max_depth}, max {st.max_leaf_tris} tris, "
        f"max {report.max_sector_vertices} verts) in {time.perf_counter() - t0:.1f}s"
    )
    return warnings, summary


class EXPORT_SCENE_OT_madagascar_bsp(bpy.types.Operator, ExportHelper):
    """Export Madagascar BSP worlds (rebuilds sectors, strips and collision trees)"""

    bl_idname = "export_scene.madagascar_bsp"
    bl_label = "Export Madagascar BSP"
    bl_options = {"REGISTER", "PRESET"}  # noqa: RUF012

    filename_ext = ".bsp"
    filter_glob: StringProperty(default="*.bsp", options={"HIDDEN"})

    use_selection: BoolProperty(
        name="Selected Only", description="Export only selected BSP objects", default=True
    )
    use_source_names: BoolProperty(
        name="Original File Names",
        description="Write every object to its imported file name in the chosen folder "
        "(off: only one object, written to the chosen file name)",
        default=True,
    )
    apply_modifiers: BoolProperty(name="Apply Modifiers", default=False)
    tristrip: EnumProperty(
        name="Triangle Strips",
        items=[
            ("AUTO", "From World", "Strips if the world flags say so (all shipped worlds)"),
            ("ON", "On", "Always write triangle strips"),
            ("OFF", "Off", "Write triangle lists"),
        ],
        default="AUTO",
    )
    max_polygons: IntProperty(
        name="Max Sector Triangles",
        description="0 = per-variant default (render 1600, Col 4096, Sky one sector)",
        default=0,
        min=0,
        max=65535,
    )
    max_sector_size: FloatProperty(
        name="Max Sector Size",
        description="Split sectors larger than this on any axis (0 = no limit)",
        default=0.0,
        min=0.0,
    )
    size_in_blender_units: BoolProperty(
        name="Size in Scene Units",
        description="Max sector size is given in scene units (else RW units)",
        default=True,
    )
    validate: BoolProperty(
        name="Validate",
        description="Check the built world (sector bounds, strips, collision tree) before writing",
        default=True,
    )

    def invoke(self, context, event):
        objs = bsp_objects(context, self.use_selection) or bsp_objects(context, False)
        if objs and objs[0].madagascar_bsp.source_name:
            src = Path(bpy.path.abspath(objs[0].madagascar_bsp.source_path or ""))
            folder = src.parent if src.parent.exists() else Path(bpy.path.abspath("//"))
            self.filepath = str(folder / objs[0].madagascar_bsp.source_name)
        return super().invoke(context, event)

    def execute(self, context):
        objs = bsp_objects(context, self.use_selection)
        # Edit Mode keeps changes (and attribute data) in its own mesh until it
        # is left: export from Object Mode, or the old geometry would be written.
        was_edit = context.mode == "EDIT_MESH"
        if was_edit:
            bpy.ops.object.mode_set(mode="OBJECT")
        try:
            return self._export(context, objs)
        finally:
            if was_edit and context.view_layer.objects.active is not None:
                bpy.ops.object.mode_set(mode="EDIT")

    def _export(self, context, objs):
        context.view_layer.update()  # current matrix_world for every object
        if not objs:
            self.report({"ERROR"}, "No BSP objects to export (import one or mark a mesh as BSP)")
            return {"CANCELLED"}
        target = Path(self.filepath)
        if not self.use_source_names and len(objs) > 1:
            self.report({"ERROR"}, "Several objects: enable 'Original File Names'")
            return {"CANCELLED"}
        options = {
            "apply_modifiers": self.apply_modifiers,
            "tristrip": self.tristrip,
            "max_polygons": self.max_polygons,
            "max_sector_size": self.max_sector_size,
            "size_in_blender_units": self.size_in_blender_units,
            "validate": self.validate,
        }
        wm = context.window_manager
        failed = 0
        for obj in objs:
            name = obj.madagascar_bsp.source_name or f"{obj.name}.bsp"
            out = target.parent / name if self.use_source_names else target
            wm.progress_begin(0, 100)
            try:
                warnings, summary = export_object(context, obj, out, options=options)
            except Exception as exc:  # noqa: BLE001
                import traceback

                traceback.print_exc()
                self.report({"ERROR"}, str(exc))
                failed += 1
                continue
            finally:
                wm.progress_end()
            for w in warnings:
                self.report({"WARNING"}, w)
            print("[madagascar]", summary)
            self.report({"INFO"}, summary)
        return {"CANCELLED"} if failed == len(objs) else {"FINISHED"}
