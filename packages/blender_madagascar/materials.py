"""Blender materials for RW render materials and collision surfaces."""

import colorsys
import hashlib

import bpy

from . import textures
from .props import props_from_material_fields

PRELIT_ATTR = "prelit"
TEX_NODE = "RW Texture"


# --------------------------------------------------------------- render


def _new_node(nodes, kind, label, x, y):
    n = nodes.new(kind)
    n.name = n.label = label
    n.location = (x, y)
    return n


def _sock(sockets, identifier):
    for s in sockets:
        if s.identifier == identifier:
            return s
    raise KeyError(identifier)


def ensure_nodes(mat) -> None:
    """Node tree on 4.2 (use_nodes) and 5.x+ (always has one; use_nodes deprecated)."""
    if mat.node_tree is None or (bpy.app.version < (5, 0, 0) and not mat.use_nodes):
        mat.use_nodes = True


# TFB blend modes, as used by the shipped materials:
#   0 opaque (alpha test ALWAYS: alpha ignored)
#   1 additive (water ripples, caustics, halos, clouds: black adds nothing)
#   3 alpha blended, with an alpha test (leaves, fences, decals)
BLEND_OPAQUE, BLEND_ADDITIVE, BLEND_ALPHA = 0, 1, 3
ALPHA_FUNC_GREATER = 5  # D3DCMP_GREATER


def blend_mode_of(p) -> int:
    return p.tfb_blend_mode if p.has_tfb else BLEND_OPAQUE


def _set_render_method(mat, mode: int) -> None:
    # Only additive needs real blending. Alpha materials use dithered
    # transparency: it writes depth, so they sort correctly and the viewport
    # grid / overlays do not show through.
    if hasattr(mat, "surface_render_method"):  # 4.2+ (EEVEE Next)
        mat.surface_render_method = "BLENDED" if mode == BLEND_ADDITIVE else "DITHERED"
    if hasattr(mat, "blend_method"):
        legacy = {BLEND_OPAQUE: "OPAQUE", BLEND_ADDITIVE: "BLEND"}.get(mode, "HASHED")
        try:
            mat.blend_method = legacy
        except TypeError:
            pass


def build_nodes(mat, image) -> None:
    """Unlit preview of the game's shading: texture x prelit colour x material
    colour, combined the way the material's TFB blend mode does."""
    p = mat.madagascar_rw
    mode = blend_mode_of(p)
    ensure_nodes(mat)
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()

    out = _new_node(nodes, "ShaderNodeOutputMaterial", "Output", 1100, 0)
    emit = _new_node(nodes, "ShaderNodeEmission", "Unlit", 700, -60)
    prelit = _new_node(nodes, "ShaderNodeVertexColor", "Prelit", -300, -200)
    prelit.layer_name = PRELIT_ATTR
    matcol = _new_node(nodes, "ShaderNodeRGB", "Material Color", -300, -400)
    c = [v / 255.0 for v in p.color]
    matcol.outputs[0].default_value = (c[0], c[1], c[2], 1.0)

    mul1 = _new_node(nodes, "ShaderNodeMix", "x Prelit", 0, 0)
    mul1.data_type = "RGBA"
    mul1.blend_type = "MULTIPLY"
    mul1.inputs["Factor"].default_value = 1.0
    mul2 = _new_node(nodes, "ShaderNodeMix", "x Material", 250, 0)
    mul2.data_type = "RGBA"
    mul2.blend_type = "MULTIPLY"
    mul2.inputs["Factor"].default_value = 1.0
    links.new(prelit.outputs["Color"], _sock(mul1.inputs, "B_Color"))
    links.new(matcol.outputs[0], _sock(mul2.inputs, "B_Color"))
    links.new(_sock(mul1.outputs, "Result_Color"), _sock(mul2.inputs, "A_Color"))
    links.new(_sock(mul2.outputs, "Result_Color"), emit.inputs["Color"])

    # alpha = texture alpha x prelit alpha x material alpha
    a1 = _new_node(nodes, "ShaderNodeMath", "Alpha x Prelit", 250, 250)
    a1.operation = "MULTIPLY"
    a2 = _new_node(nodes, "ShaderNodeMath", "Alpha x Material", 450, 300)
    a2.operation = "MULTIPLY"
    a2.inputs[1].default_value = c[3]
    links.new(prelit.outputs["Alpha"], a1.inputs[1])
    links.new(a1.outputs[0], a2.inputs[0])
    alpha = a2.outputs[0]
    if p.has_tfb and p.tfb_alpha_func == ALPHA_FUNC_GREATER:
        test = _new_node(nodes, "ShaderNodeMath", "Alpha Test", 650, 350)
        test.operation = "GREATER_THAN"
        test.inputs[1].default_value = p.tfb_alpha_ref / 255.0
        keep = _new_node(nodes, "ShaderNodeMath", "Alpha Tested", 850, 350)
        keep.operation = "MULTIPLY"
        links.new(alpha, test.inputs[0])
        links.new(alpha, keep.inputs[0])
        links.new(test.outputs[0], keep.inputs[1])
        alpha = keep.outputs[0]

    transp = _new_node(nodes, "ShaderNodeBsdfTransparent", "Transparent", 700, 150)
    if mode == BLEND_OPAQUE:
        nodes.remove(transp)
        links.new(emit.outputs[0], out.inputs["Surface"])
    elif mode == BLEND_ADDITIVE:
        # dst + src * alpha: a fully transparent surface plus the emission
        links.new(alpha, emit.inputs["Strength"])
        add = _new_node(nodes, "ShaderNodeAddShader", "Additive", 900, 0)
        links.new(transp.outputs[0], add.inputs[0])
        links.new(emit.outputs[0], add.inputs[1])
        links.new(add.outputs[0], out.inputs["Surface"])
    else:
        mix_sh = _new_node(nodes, "ShaderNodeMixShader", "Alpha Blend", 900, 0)
        links.new(alpha, mix_sh.inputs["Fac"])
        links.new(transp.outputs[0], mix_sh.inputs[1])
        links.new(emit.outputs[0], mix_sh.inputs[2])
        links.new(mix_sh.outputs[0], out.inputs["Surface"])

    if p.textured:
        uvmap = _new_node(nodes, "ShaderNodeUVMap", "UV", -600, 100)
        uvmap.uv_map = "UVMap"
        tex = _new_node(nodes, "ShaderNodeTexImage", TEX_NODE, -350, 150)
        tex.image = image
        tex.interpolation = "Closest" if p.filter_mode in ("1", "3", "5") else "Linear"
        tex.extension = "EXTEND" if p.address_u == "3" and p.address_v == "3" else "REPEAT"
        links.new(uvmap.outputs["UV"], tex.inputs["Vector"])
        links.new(tex.outputs["Color"], _sock(mul1.inputs, "A_Color"))
        links.new(tex.outputs["Alpha"], a1.inputs[0])
        nodes.active = tex
    else:
        _sock(mul1.inputs, "A_Color").default_value = (1, 1, 1, 1)
        a1.inputs[0].default_value = 1.0

    _set_render_method(mat, mode)
    if hasattr(mat, "use_backface_culling"):
        mat.use_backface_culling = False
    mat.diffuse_color = (c[0], c[1], c[2], 1.0)


def rebuild_preview(mat) -> None:
    """Rebuild one RW material's preview nodes, keeping its current image."""
    img = None
    if mat.node_tree is not None and (node := mat.node_tree.nodes.get(TEX_NODE)):
        img = node.image
    p = mat.madagascar_rw
    if img is None and p.textured and p.texture_name:
        img = textures.get_image(p.texture_name, None)
    build_nodes(mat, img)


def refresh_texture_node(mat) -> None:
    """Point the texture node at the image named by the texture property."""
    if mat.node_tree is None:
        return
    node = mat.node_tree.nodes.get(TEX_NODE)
    if node is None:
        return
    name = mat.madagascar_rw.texture_name
    img = textures._existing(name) if name else None
    if img is None and name:
        img = textures.get_image(name, None)
    node.image = img


def render_material(rw_material, stamp: int, library, cache: dict):
    """Blender material for an RW_Material, reused when the bytes match."""
    from madformats.worldbuild.materials import material_fields
    from madformats.worldbuild.serialize import material_to_b64

    blob = material_to_b64(rw_material, stamp)
    key = hashlib.sha1(blob.encode()).hexdigest()
    if key in cache:
        return cache[key]
    for mat in bpy.data.materials:
        if mat.madagascar_rw.is_rw and mat.madagascar_rw.blob == blob:
            cache[key] = mat
            return mat

    f = material_fields(rw_material)
    name = f.texture_name or "RW_Material"
    mat = bpy.data.materials.new(name)
    p = mat.madagascar_rw
    p.is_rw = True
    p.blob = blob
    props_from_material_fields(p, f)
    image = textures.get_image(f.texture_name, library) if f.textured else None
    build_nodes(mat, image)
    cache[key] = mat
    return mat


# --------------------------------------------------------------- collision


def surface_color(surface: int) -> tuple[float, float, float, float]:
    h = (surface * 0.6180339887) % 1.0
    s = 0.55 + 0.35 * ((surface >> 4) & 1)
    v = 0.95 - 0.25 * ((surface >> 5) & 1)
    r, g, b = colorsys.hsv_to_rgb(h, s, v)
    return (r, g, b, 1.0)


def collision_material(surface: int):
    name = f"COL_{surface}"
    for mat in bpy.data.materials:
        if mat.madagascar_rw.col_surface == surface and mat.name.startswith("COL_"):
            return mat
    mat = bpy.data.materials.new(name)
    mat.madagascar_rw.col_surface = surface
    col = surface_color(surface)
    mat.diffuse_color = col
    ensure_nodes(mat)
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = col
    return mat


def surface_of(mat) -> int | None:
    if mat is None:
        return None
    s = mat.madagascar_rw.col_surface
    if s >= 0:
        return s
    if mat.name.startswith("COL_"):
        try:
            return int(mat.name[4:].split(".")[0])
        except ValueError:
            return None
    return None
