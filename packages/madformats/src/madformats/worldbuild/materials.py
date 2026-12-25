"""Editable fields of an RW material, independent of any editor.

``material_fields`` lists the values an editor exposes; ``apply_material_fields``
writes (possibly changed) values back onto a material parsed from its original
bytes. Applying the unchanged fields of a material gives the same bytes again,
so everything the editor does not show (texture plugins, MatFX, TFB curves,
texture sets, unknown bits) is kept as it was.
"""

import copy
from dataclasses import dataclass, field

from madformats.lib.rw_basics import RWColor32
from madformats.sections.MATERIAL_0007 import RW_Material
from madformats.sections.MATERIALEFFECTSPLUGIN_0120 import (
    RW_MaterialEffectsPlugin,
    RW_MaterialEffectsPlugin_EffectType,
    RW_MatFXEffectNull,
    RW_MatFXEffectUVTransform,
)
from madformats.sections.STRING_0002 import RW_String
from madformats.sections.TEXTURE_0006 import RW_Texture
from madformats.sections.TFB.TFBMATERIAL_800000F6 import (
    RpTFBMaterialFlags,
    RpTFBUVAnimation,
    RW_TFB_TFBMaterial,
)

UV_ANIM_FIELDS = (
    "uScrollRate",
    "vScrollRate",
    "uAmplitude",
    "vAmplitude",
    "uFrequency",
    "vFrequency",
    "uPhase",
    "vPhase",
)

FILTER_MODES = (
    "NAFILTERMODE",
    "NEAREST",
    "LINEAR",
    "MIPNEAREST",
    "MIPLINEAR",
    "LINEARMIPNEAREST",
    "LINEARMIPLINEAR",
)
ADDRESS_MODES = ("NATEXTUREADDRESS", "WRAP", "MIRROR", "CLAMP", "BORDER")


@dataclass
class MaterialFields:
    color: tuple[int, int, int, int] = (255, 255, 255, 255)
    ambient: float = 1.0
    specular: float = 1.0
    diffuse: float = 1.0

    textured: bool = False
    texture_name: str = ""
    alpha_name: str = ""
    filter_mode: int = 2
    address_u: int = 1
    address_v: int = 1
    use_mips: bool = True

    has_tfb: bool = False
    tfb_flags: int = 0x201
    tfb_blend_mode: int = 0
    tfb_alpha_ref: int = 2
    tfb_alpha_func: int = 8
    tfb_uv_anim: tuple[float, ...] = (0.0,) * 8
    tfb_unknown_2d8: int = 0
    # read-only facts for display
    info: list[str] = field(default_factory=list)


def _find(material: RW_Material, cls):
    for child in material.extension.children:
        if isinstance(child, cls):
            return child
    return None


def material_fields(m: RW_Material) -> MaterialFields:
    s = m.struct
    f = MaterialFields(
        color=(s.color.r, s.color.g, s.color.b, s.color.a),
        ambient=s.ambient,
        specular=s.specular,
        diffuse=s.diffuse,
    )
    info: list[str] = []
    if s.isTextured and m.texture is not None:
        t = m.texture
        f.textured = True
        f.texture_name = t.diffuseTextureName.content
        f.alpha_name = t.alphaTextureName.content
        f.filter_mode = t.struct.filterMode
        f.address_u = t.struct.addressModes & 0xF
        f.address_v = (t.struct.addressModes >> 4) & 0xF
        f.use_mips = bool(t.struct.useMipLevels)
    tfb = _find(m, RW_TFB_TFBMaterial)
    if tfb is not None and tfb.is_typed:
        f.has_tfb = True
        f.tfb_flags = tfb.flags.encode()
        f.tfb_blend_mode = tfb.blendMode
        f.tfb_alpha_ref = tfb.alphaTestRef
        f.tfb_alpha_func = tfb.alphaTestFunc
        f.tfb_uv_anim = tuple(getattr(tfb.uvAnim, n) for n in UV_ANIM_FIELDS)
        f.tfb_unknown_2d8 = tfb.unknown_2D8
        info.append(f"TFB material v{tfb.version & 0xFF:#x}")
        if tfb.texSets:
            info.append(f"{len(tfb.texSets)} texture set(s)")
        if tfb.colourCurve is not None:
            info.append("colour curve")
        if tfb.alphaCurve is not None:
            info.append("alpha curve")
    elif tfb is not None:
        info.append("TFB material (untyped, kept as is)")
    fx = _find(m, RW_MaterialEffectsPlugin)
    if fx is not None:
        info.append(f"MatFX {fx.effectType.name}")
    f.info = info
    return f


def _sync_uv_effect(m: RW_Material, moving: bool) -> None:
    """The MatFX UV transform chunk of a moving texture. In the shipped worlds
    exactly the materials with UV animation have one, before the TFB chunk."""
    uv = RW_MaterialEffectsPlugin_EffectType.rwMATFXEFFECTUVTRANSFORM
    fx = _find(m, RW_MaterialEffectsPlugin)
    if moving and fx is None:
        fx = RW_MaterialEffectsPlugin(
            effectType=uv, effects=[RW_MatFXEffectUVTransform(), RW_MatFXEffectNull()]
        )
        m.extension.children.insert(0, fx)
    elif not moving and fx is not None and fx.effectType == uv:
        m.extension.children = [c for c in m.extension.children if c is not fx]


def apply_material_fields(
    m: RW_Material, f: MaterialFields, prototype: RW_Material | None = None
) -> RW_Material:
    """Write ``f`` onto ``m`` in place and return it.

    ``prototype`` provides the texture chunk (with its plugin extensions) when
    a material that had no texture gets one.
    """
    s = m.struct
    s.color = RWColor32(*(int(c) & 0xFF for c in f.color))
    s.ambient, s.specular, s.diffuse = f.ambient, f.specular, f.diffuse

    if f.textured and f.texture_name:
        if m.texture is None:
            src = prototype.texture if prototype is not None else None
            m.texture = copy.deepcopy(src) if src is not None else RW_Texture()
        t = m.texture
        s.isTextured = 1
        if t.diffuseTextureName.content != f.texture_name:
            t.diffuseTextureName = RW_String(content=f.texture_name)
        if t.alphaTextureName.content != f.alpha_name:
            t.alphaTextureName = RW_String(content=f.alpha_name)
        t.struct.filterMode = f.filter_mode & 0xFF
        t.struct.addressModes = (f.address_u & 0xF) | ((f.address_v & 0xF) << 4)
        t.struct.useMipLevels = bool(f.use_mips)
    else:
        s.isTextured = 0
        m.texture = None

    tfb = _find(m, RW_TFB_TFBMaterial)
    if f.has_tfb:
        if tfb is None:
            tfb = RW_TFB_TFBMaterial()
            m.extension.children.append(tfb)
        if tfb.is_typed:
            tfb.flags = RpTFBMaterialFlags.decode(f.tfb_flags)
            _sync_uv_effect(m, tfb.flags.uvTransform)
            tfb.blendMode = f.tfb_blend_mode
            tfb.alphaTestRef = f.tfb_alpha_ref
            tfb.alphaTestFunc = f.tfb_alpha_func
            if tuple(getattr(tfb.uvAnim, n) for n in UV_ANIM_FIELDS) != tuple(
                f.tfb_uv_anim
            ):
                tfb.uvAnim = RpTFBUVAnimation(*f.tfb_uv_anim)
            tfb.unknown_2D8 = f.tfb_unknown_2d8 & 0xFF
    return m


def default_material(prototype: RW_Material | None = None) -> RW_Material:
    """A new material: a copy of ``prototype`` (keeps its plugin layout) or a
    plain textured TFB material."""
    if prototype is not None:
        return copy.deepcopy(prototype)
    m = RW_Material()
    m.struct.color = RWColor32(255, 255, 255, 255)
    m.struct.ambient = m.struct.specular = m.struct.diffuse = 1.0
    m.extension.children.append(RW_TFB_TFBMaterial())
    return m
