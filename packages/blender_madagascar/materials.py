"""Blender materials for RW render materials and collision surfaces."""

import colorsys
import hashlib

import bpy
from mathutils import Color

from . import textures
from .props import props_from_material_fields

PRELIT_ATTR = "prelit"
TEX_NODE = "RW Texture"
OVER = "madagascar_over"  # custom property: the layers a base material shows
MOTION_NODE = "Texture Motion"
NODE_NOTES = (
    "DON'T EDIT THESE NODES! NOT EXPORTED",
    "EDIT IN: Material Properties > RenderWare Material",
)


# --------------------------------------------------------------- render


def _new_node(nodes, kind, label, x, y):
    n = nodes.new(kind)
    n.name = n.label = label
    n.location = (x, y)
    return n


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


SHADING_GROUP = "Madagascar Shading"
BRIGHTNESS = "Brightness"


def shading_group():
    """Shared node group: texture x prelit x material x brightness.

    The game multiplies the stored (sRGB) values and doubles the result, so a
    vertex colour of 128 is full brightness. Node colours are linear, hence the
    conversion around the product."""
    ng = bpy.data.node_groups.get(SHADING_GROUP)
    if ng is not None:
        return ng
    ng = bpy.data.node_groups.new(SHADING_GROUP, "ShaderNodeTree")
    nodes, link = ng.nodes, ng.links.new
    for name in ("Texture", "Prelit", "Material"):
        ng.interface.new_socket(name, in_out="INPUT", socket_type="NodeSocketColor")
    ng.interface.new_socket("Color", in_out="OUTPUT", socket_type="NodeSocketColor")
    group_in, group_out = nodes.new("NodeGroupInput"), nodes.new("NodeGroupOutput")

    def vec(op, a, b, c=None):
        n = nodes.new("ShaderNodeVectorMath")
        n.operation = op
        for sock, v in zip(n.inputs, (a, b, c), strict=False):
            if isinstance(v, bpy.types.NodeSocket):
                link(v, sock)
            elif v is not None:
                sock.default_value = (v, v, v)
        return n.outputs[0]

    def power(value, exponent):
        n = nodes.new("ShaderNodeGamma")
        n.inputs["Gamma"].default_value = exponent
        link(value, n.inputs["Color"])
        return n.outputs[0]

    def encode(linear):  # linear -> sRGB: a power curve with a straight part near black
        curve = vec("MULTIPLY_ADD", power(linear, 1 / 2.4), 1.055, -0.055)
        straight = vec("MULTIPLY", vec("MINIMUM", linear, 0.0031308), 12.92)
        return vec("MAXIMUM", curve, straight)

    def decode(srgb):
        curve = power(vec("MULTIPLY_ADD", srgb, 1 / 1.055, 0.055 / 1.055), 2.4)
        over = vec("MULTIPLY", vec("MAXIMUM", vec("SUBTRACT", srgb, 0.04045), 0.0), 100.0)
        return vec("MINIMUM", curve, vec("MULTIPLY_ADD", srgb, 1 / 12.92, over))

    brightness = nodes.new("ShaderNodeValue")
    brightness.name = brightness.label = BRIGHTNESS
    brightness.outputs[0].default_value = 2.0 if bpy.context.scene.madagascar_game_preview else 1.0
    product = encode(group_in.outputs["Texture"])
    product = vec("MULTIPLY", product, encode(group_in.outputs["Prelit"]))
    product = vec("MULTIPLY", product, encode(group_in.outputs["Material"]))
    product = vec("MULTIPLY", product, brightness.outputs[0])
    link(decode(vec("MINIMUM", product, 1.0)), group_out.inputs[0])
    return ng


def set_game_preview(scene, on: bool) -> None:
    """Brightness and colour management like the game, or back to normal."""
    if on:  # materials of an older add-on version do not use the group yet
        for mat in bpy.data.materials:
            if mat.madagascar_rw.is_rw and not (
                mat.node_tree
                and any(getattr(n, "node_tree", None) == shading_group() for n in mat.node_tree.nodes)
            ):
                rebuild_preview(mat)
    ng = bpy.data.node_groups.get(SHADING_GROUP)
    if ng is not None:
        ng.nodes[BRIGHTNESS].outputs[0].default_value = 2.0 if on else 1.0
    view = scene.view_settings
    if on:
        if "madagascar_view" not in scene:
            scene["madagascar_view"] = [
                view.view_transform,
                view.look,
                str(view.exposure),
                str(view.gamma),
            ]
        view.view_transform = "Standard"  # AgX, the default, washes the colours out
        view.look, view.exposure, view.gamma = "None", 0.0, 1.0
    elif "madagascar_view" in scene:
        transform, look, exposure, gamma = scene["madagascar_view"]
        view.view_transform = transform
        view.look, view.exposure, view.gamma = look, float(exposure), float(gamma)
        del scene["madagascar_view"]


def _set_render_method(mat, mode: int) -> None:
    # Alpha materials use dithered transparency: it writes depth, so they sort
    # correctly and the viewport grid / overlays do not show through. Additive
    # needs real blending, and so do terrain layers: a dithered face at exactly
    # the depth of the face below turns it black where the layer is transparent.
    blended = mode == BLEND_ADDITIVE or (mode != BLEND_OPAQUE and mat.madagascar_rw.is_layer)
    if hasattr(mat, "surface_render_method"):  # 4.2+ (EEVEE Next)
        mat.surface_render_method = "BLENDED" if blended else "DITHERED"
    if hasattr(mat, "blend_method"):
        legacy = "BLEND" if blended else "OPAQUE" if mode == BLEND_OPAQUE else "HASHED"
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
    if nt.animation_data is not None:  # drivers of the old motion node
        for curve in list(nt.animation_data.drivers):
            nt.animation_data.drivers.remove(curve)
    nodes.clear()

    out = _new_node(nodes, "ShaderNodeOutputMaterial", "Output", 1100, 0)
    emit = _new_node(nodes, "ShaderNodeEmission", "Unlit", 700, -60)
    prelit = _new_node(nodes, "ShaderNodeVertexColor", "Prelit", -300, -200)
    prelit.layer_name = PRELIT_ATTR
    matcol = _new_node(nodes, "ShaderNodeRGB", "Material Color", -300, -400)
    c = [v / 255.0 for v in p.color]
    # stored like the texture colours (sRGB), node values are linear
    linear = (*Color(c[:3]).from_srgb_to_scene_linear(), 1.0)
    matcol.outputs[0].default_value = linear

    shade = _new_node(nodes, "ShaderNodeGroup", "Texture x Prelit x Material", 200, 0)
    shade.node_tree = shading_group()
    links.new(prelit.outputs["Color"], shade.inputs["Prelit"])
    links.new(matcol.outputs[0], shade.inputs["Material"])
    links.new(shade.outputs["Color"], emit.inputs["Color"])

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
        if p.has_tfb and p.motion:
            _add_motion(nt, uvmap, tex, tuple(p.tfb_uv_anim))
        links.new(tex.outputs["Color"], shade.inputs["Texture"])
        links.new(tex.outputs["Alpha"], a1.inputs[0])
        nodes.active = tex
    else:
        shade.inputs["Texture"].default_value = (1, 1, 1, 1)
        a1.inputs[0].default_value = 1.0

    # the nodes are only a preview: say so where people would edit them
    for i, text in enumerate(NODE_NOTES):
        note = _new_node(nodes, "NodeFrame", text, -600, 780 - 150 * i)
        note.label_size = 64
        note.use_custom_color = True
        note.color = (0.7, 0.02, 0.02)
        note.shrink = False
        note.width, note.height = 1900, 130

    _add_layers(mat, out)
    _set_render_method(mat, mode)
    if hasattr(mat, "use_backface_culling"):
        mat.use_backface_culling = False
    mat.diffuse_color = linear


def _add_layers(mat, out) -> None:
    """Blend the texture layers of merged ground over its base (see ground.py)."""
    from . import ground

    above = ground.layers_over(mat)
    mat.pop(OVER, None)
    if not above:
        return
    mat[OVER] = ground._signature(above)
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    surface = out.inputs["Surface"].links[0].from_socket
    # a mesh with separate copies lacks the colours below, which would then read as opaque
    mask = _new_node(nodes, "ShaderNodeAttribute", "Has Layers", -600, -500)
    mask.attribute_name = ground.MASK
    has = _new_node(nodes, "ShaderNodeMath", "Merged", -300, -500)
    has.operation = "GREATER_THAN"
    has.inputs[1].default_value = 0.5
    links.new(mask.outputs["Fac"], has.inputs[0])
    for level, layer in enumerate(above, 1):
        p, n, y = layer.madagascar_rw, level + 1, -900 * level
        c = [v / 255.0 for v in p.color]
        prelit = _new_node(nodes, "ShaderNodeVertexColor", f"Prelit {n}", -300, y - 200)
        prelit.layer_name = ground.color_name(level)
        shade = _new_node(nodes, "ShaderNodeGroup", f"Layer {n}", 200, y)
        shade.node_tree = shading_group()
        shade.inputs["Material"].default_value = (*Color(c[:3]).from_srgb_to_scene_linear(), 1.0)
        links.new(prelit.outputs["Color"], shade.inputs["Prelit"])

        def math(op, name, a, b, x, y=y):
            node = _new_node(nodes, "ShaderNodeMath", name, x, y + 250)
            node.operation = op
            links.new(a, node.inputs[0])
            if isinstance(b, bpy.types.NodeSocket):
                links.new(b, node.inputs[1])
            else:
                node.inputs[1].default_value = b
            return node.outputs[0]

        alpha = math("MULTIPLY", f"Opacity {n}", prelit.outputs["Alpha"], c[3], 0)
        alpha = math("MULTIPLY", f"Shown {n}", alpha, has.outputs[0], 100)
        if p.textured:
            uvmap = _new_node(nodes, "ShaderNodeUVMap", f"UV {n}", -600, y + 100)
            uvmap.uv_map = ground.uv_name(level)
            tex = _new_node(nodes, "ShaderNodeTexImage", f"{TEX_NODE} {n}", -350, y + 150)
            source = layer.node_tree.nodes.get(TEX_NODE) if layer.node_tree else None
            tex.image = source.image if source is not None else None
            tex.interpolation = "Closest" if p.filter_mode in ("1", "3", "5") else "Linear"
            tex.extension = "EXTEND" if p.address_u == "3" and p.address_v == "3" else "REPEAT"
            links.new(uvmap.outputs["UV"], tex.inputs["Vector"])
            if p.has_tfb and p.motion:
                _add_motion(nt, uvmap, tex, tuple(p.tfb_uv_anim), f" {n}")
            links.new(tex.outputs["Color"], shade.inputs["Texture"])
            alpha = math("MULTIPLY", f"Alpha {n}", alpha, tex.outputs["Alpha"], 200)
        else:
            shade.inputs["Texture"].default_value = (1, 1, 1, 1)
        if p.has_tfb and p.tfb_alpha_func == ALPHA_FUNC_GREATER:
            test = math("GREATER_THAN", f"Alpha Test {n}", alpha, p.tfb_alpha_ref / 255.0, 400)
            alpha = math("MULTIPLY", f"Alpha Tested {n}", alpha, test, 600)
        emit = _new_node(nodes, "ShaderNodeEmission", f"Unlit {n}", 700, y)
        links.new(shade.outputs["Color"], emit.inputs["Color"])
        if blend_mode_of(p) == BLEND_ADDITIVE:
            links.new(alpha, emit.inputs["Strength"])
            over = _new_node(nodes, "ShaderNodeAddShader", f"Blend {n}", 900, y)
            links.new(surface, over.inputs[0])
            links.new(emit.outputs[0], over.inputs[1])
        else:
            over = _new_node(nodes, "ShaderNodeMixShader", f"Blend {n}", 900, y)
            links.new(alpha, over.inputs["Fac"])
            links.new(surface, over.inputs[1])
            links.new(emit.outputs[0], over.inputs[2])
        surface = over.outputs[0]
    links.new(surface, out.inputs["Surface"])


def _show_in_bases(mat) -> None:
    """A layer has changed: update the merged ground that shows it."""
    from . import ground

    for base in ground.bases_under(mat):
        rebuild_preview(base)


def _add_motion(nt, uvmap, tex, anim, suffix="") -> None:
    """Move the texture along the timeline like the game does with its clock.

    The game adds (u, -v) to the stored coordinates. Blender's V is flipped, so
    both are added here."""
    move = _new_node(nt.nodes, "ShaderNodeVectorMath", MOTION_NODE + suffix, -480, tex.location.y - 210)
    move.operation = "ADD"
    move.inputs[1].default_value = (0.0, 0.0, 0.0)
    for axis in range(2):
        scroll, sway, freq, phase = anim[axis::2]
        if not (scroll or sway):
            continue
        driver = move.inputs[1].driver_add("default_value", axis).driver
        driver.type = "SCRIPTED"
        for name, path in (("fps", "render.fps"), ("base", "render.fps_base")):
            var = driver.variables.new()
            var.name, var.type = name, "CONTEXT_PROP"
            var.targets[0].context_property = "ACTIVE_SCENE"
            var.targets[0].data_path = path
        t = "frame * base / fps"
        driver.expression = f"{t} * {scroll:.6g} + sin({t} * {freq:.6g} + {phase:.6g}) * {sway:.6g}"
    nt.links.new(uvmap.outputs["UV"], move.inputs[0])
    nt.links.new(move.outputs[0], tex.inputs["Vector"])


def mark_layer(mat) -> None:
    """Preview this material as a terrain layer over coincident faces."""
    if mat.madagascar_rw.is_rw and not mat.madagascar_rw.is_layer:
        mat.madagascar_rw.is_layer = True
        _set_render_method(mat, blend_mode_of(mat.madagascar_rw))


def rebuild_preview(mat) -> None:
    """Rebuild one RW material's preview nodes, keeping its current image."""
    img = None
    if mat.node_tree is not None and (node := mat.node_tree.nodes.get(TEX_NODE)):
        img = node.image
    p = mat.madagascar_rw
    if img is None and p.textured and p.texture_name:
        img = textures.get_image(p.texture_name, None)
    build_nodes(mat, img)
    _show_in_bases(mat)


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
    _show_in_bases(mat)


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
