"""Build RenderWare worlds (BSP) from flat, editable geometry.

    mesh, template = world_to_mesh(load_bsp("4_golf_21_Col.bsp"))
    ... edit mesh ...
    world, report = mesh_to_world(mesh, template, BuildParams.defaults_for("Col"))
    save_bsp(world, "4_golf_21_Col.bsp")
"""

from madformats.worldbuild.assemble import BuildReport, mesh_to_world
from madformats.worldbuild.flatten import template_from_world, weld_mesh, world_to_mesh
from madformats.worldbuild.model import (
    VARIANTS,
    WeightKey,
    WorldMesh,
    WorldTemplate,
    variant_from_name,
)
from madformats.worldbuild.sectorize import BuildParams

__all__ = [
    "VARIANTS",
    "BuildParams",
    "BuildReport",
    "WeightKey",
    "WorldMesh",
    "WorldTemplate",
    "mesh_to_world",
    "template_from_world",
    "variant_from_name",
    "weld_mesh",
    "world_to_mesh",
]
