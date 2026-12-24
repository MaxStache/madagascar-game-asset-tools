try:
    from madformats.lib.rw_basics import RW_Section, RW_Section_NotImplemented
    from madformats.lib.rwConstants import RWSectionType
except ImportError:
    from madformats.lib.rw_basics import RW_Section, RW_Section_NotImplemented
    from madformats.lib.rwConstants import RWSectionType

from madformats.sections.ANIMANIMATION_001B import RW_AnimAnimation
from madformats.sections.ATOMIC_0014 import RW_Atomic
from madformats.sections.ATOMICSECT_0009 import RW_AtomicSector
from madformats.sections.BINMESHPLUGIN_050E import RW_BinMeshPlugin
from madformats.sections.CAMERA_0005 import RW_Camera
from madformats.sections.CLUMP_0010 import RW_Clump
from madformats.sections.COLLISIONPLG_011D import RW_CollisionPlugin
from madformats.sections.EXTENSION_0003 import RW_Extension
from madformats.sections.FRAMELIST_000E import RW_FrameList
from madformats.sections.GEOMETRY_000F import RW_Geometry
from madformats.sections.GEOMETRYLIST_001A import RW_GeometryList
from madformats.sections.HANIMPLUGIN_011E import RW_HAnimPlugin
from madformats.sections.MATERIAL_0007 import RW_Material
from madformats.sections.MATERIALEFFECTSPLUGIN_0120 import RW_MaterialEffectsPlugin
from madformats.sections.MATLIST_0008 import RW_MaterialList
from madformats.sections.PLANESECT_000A import RW_PlaneSector
from madformats.sections.RIGHTTORENDER_001F import RW_RightToRender

# ----
# Rockstar Games
from madformats.sections.Rockstar.FRAME_0253F2FE import RW_Rockstar_Frame
from madformats.sections.Rockstar.REFLECTIONMATERIAL_0253F2FC import (
    RW_Rockstar_ReflectionMaterial,
)
from madformats.sections.Rockstar.SPECULARMATERIAL_0253F2F6 import (
    RW_Rockstar_SpecularMaterial,
)
from madformats.sections.RWA.STREAM_080D import RWA_Stream, RWA_StreamSegment
from madformats.sections.RWA.STREAM_DATA_080F import RWA_Stream_Data
from madformats.sections.RWA.STREAM_HDR_080E import RWA_Stream_Header
from madformats.sections.RWA.WAVE_0802 import RWA_Wave
from madformats.sections.RWA.WAVEDATA_0804 import RWA_WaveData

# ----
# RWA - RenderWare Audio
from madformats.sections.RWA.WAVEDICT_0809 import RW_WaveDict
from madformats.sections.RWA.WAVEDICT_DICT_080A import RW_WaveDict_Dict
from madformats.sections.RWA.WAVEDICT_WAVE_080C import RW_WaveDict_Wave
from madformats.sections.RWA.WAVESTRUCT_0803 import RWA_WaveStruct
from madformats.sections.SKINPLUGIN_0116 import RW_SkinPlugin

# SKY (PS2)
from madformats.sections.SKYMIPMAPVAL_0110 import RW_SkyMipmapVal
from madformats.sections.STRING_0002 import RW_String
from madformats.sections.TEXDICTIONARY_0016 import RW_TextureDictionary
from madformats.sections.TEXTURE_0006 import RW_Texture
from madformats.sections.TEXTURENATIVE_0015 import RW_TextureNative
from madformats.sections.TFB.TFBMATERIAL_800000F6 import RW_TFB_TFBMaterial
from madformats.sections.TFB.TFBSECTOR_800000D4 import RW_TFB_SectorExtD4
from madformats.sections.TFB.TFBSECTOR_800000FE import RW_TFB_SectorExtFE
from madformats.sections.TFB.TFBWORLD_800000B0 import RW_TFB_WorldExtB0
from madformats.sections.TFB.TFBTEXTURE1_800000DD import RW_TFB_TFBTextureExt1
from madformats.sections.USERDATAPLUGIN_011F import RW_UserDataPlugin
from madformats.sections.WORLD_000B import RW_World

# ----

# fmt: off
SECTION_REGISTRY: dict[int, type[RW_Section]] = {
    RWSectionType.rwID_NAOBJECT.value             : RW_Section_NotImplemented,
    RWSectionType.rwID_STRUCT.value               : RW_Section_NotImplemented,
    RWSectionType.rwID_STRING.value               : RW_String,
    RWSectionType.rwID_EXTENSION.value            : RW_Extension,
    RWSectionType.rwID_CAMERA.value               : RW_Camera,
    RWSectionType.rwID_TEXTURE.value              : RW_Texture,
    RWSectionType.rwID_MATERIAL.value             : RW_Material,
    RWSectionType.rwID_MATLIST.value              : RW_MaterialList,
    RWSectionType.rwID_ATOMICSECT.value           : RW_AtomicSector,
    RWSectionType.rwID_PLANESECT.value            : RW_PlaneSector,
    RWSectionType.rwID_WORLD.value                : RW_World,
    RWSectionType.rwID_SPLINE.value               : RW_Section_NotImplemented,
    RWSectionType.rwID_MATRIX.value               : RW_Section_NotImplemented,
    RWSectionType.rwID_FRAMELIST.value            : RW_FrameList,
    RWSectionType.rwID_GEOMETRY.value             : RW_Geometry,
    RWSectionType.rwID_CLUMP.value                : RW_Clump,
    RWSectionType.rwID_LIGHT.value                : RW_Section_NotImplemented,
    RWSectionType.rwID_UNICODESTRING.value        : RW_Section_NotImplemented,
    RWSectionType.rwID_ATOMIC.value               : RW_Atomic,
    RWSectionType.rwID_TEXTURENATIVE.value        : RW_TextureNative,
    RWSectionType.rwID_TEXDICTIONARY.value        : RW_TextureDictionary,
    RWSectionType.rwID_ANIMDATABASE.value         : RW_Section_NotImplemented,
    RWSectionType.rwID_IMAGE.value                : RW_Section_NotImplemented,
    RWSectionType.rwID_SKINANIMATION.value        : RW_Section_NotImplemented,
    RWSectionType.rwID_GEOMETRYLIST.value         : RW_GeometryList,
    RWSectionType.rwID_ANIMANIMATION.value        : RW_AnimAnimation,
    RWSectionType.rwID_TEAM.value                 : RW_Section_NotImplemented,
    RWSectionType.rwID_CROWD.value                : RW_Section_NotImplemented,
    RWSectionType.rwID_DMORPHANIMATION.value      : RW_Section_NotImplemented,
    RWSectionType.rwID_RIGHTTORENDER.value        : RW_RightToRender,
    RWSectionType.rwID_MTEFFECTNATIVE.value       : RW_Section_NotImplemented,
    RWSectionType.rwID_MTEFFECTDICT.value         : RW_Section_NotImplemented,
    RWSectionType.rwID_TEAMDICTIONARY.value       : RW_Section_NotImplemented,
    RWSectionType.rwID_PITEXDICTIONARY.value      : RW_Section_NotImplemented,
    RWSectionType.rwID_TOC.value                  : RW_Section_NotImplemented,
    RWSectionType.rwID_PRTSTDGLOBALDATA.value     : RW_Section_NotImplemented,
    RWSectionType.rwID_ALTPIPE.value              : RW_Section_NotImplemented,
    RWSectionType.rwID_PIPEDS.value               : RW_Section_NotImplemented,
    RWSectionType.rwID_PATCHMESH.value            : RW_Section_NotImplemented,
    RWSectionType.rwID_CHUNKGROUPSTART.value      : RW_Section_NotImplemented,
    RWSectionType.rwID_CHUNKGROUPEND.value        : RW_Section_NotImplemented,
    RWSectionType.rwID_UVANIMDICT.value           : RW_Section_NotImplemented,
    RWSectionType.rwID_COLLTREE.value             : RW_Section_NotImplemented,
    RWSectionType.rwID_METRICSPLUGIN.value        : RW_Section_NotImplemented,
    RWSectionType.rwID_SPLINEPLUGIN.value         : RW_Section_NotImplemented,
    RWSectionType.rwID_STEREOPLUGIN.value         : RW_Section_NotImplemented,
    RWSectionType.rwID_VRMLPLUGIN.value           : RW_Section_NotImplemented,
    RWSectionType.rwID_MORPHPLUGIN.value          : RW_Section_NotImplemented,
    RWSectionType.rwID_PVSPLUGIN.value            : RW_Section_NotImplemented,
    RWSectionType.rwID_MEMLEAKPLUGIN.value        : RW_Section_NotImplemented,
    RWSectionType.rwID_ANIMPLUGIN.value           : RW_Section_NotImplemented,
    RWSectionType.rwID_GLOSSPLUGIN.value          : RW_Section_NotImplemented,
    RWSectionType.rwID_LOGOPLUGIN.value           : RW_Section_NotImplemented,
    RWSectionType.rwID_MEMINFOPLUGIN.value        : RW_Section_NotImplemented,
    RWSectionType.rwID_RANDOMPLUGIN.value         : RW_Section_NotImplemented,
    RWSectionType.rwID_PNGIMAGEPLUGIN.value       : RW_Section_NotImplemented,
    RWSectionType.rwID_BONEPLUGIN.value           : RW_Section_NotImplemented,
    RWSectionType.rwID_VRMLANIMPLUGIN.value       : RW_Section_NotImplemented,
    RWSectionType.rwID_SKYMIPMAPVAL.value         : RW_SkyMipmapVal,
    RWSectionType.rwID_MRMPLUGIN.value            : RW_Section_NotImplemented,
    RWSectionType.rwID_LODATMPLUGIN.value         : RW_Section_NotImplemented,
    RWSectionType.rwID_MEPLUGIN.value             : RW_Section_NotImplemented,
    RWSectionType.rwID_LTMAPPLUGIN.value          : RW_Section_NotImplemented,
    RWSectionType.rwID_REFINEPLUGIN.value         : RW_Section_NotImplemented,
    RWSectionType.rwID_SKINPLUGIN.value           : RW_SkinPlugin,
    RWSectionType.rwID_LABELPLUGIN.value          : RW_Section_NotImplemented,
    RWSectionType.rwID_PARTICLESPLUGIN.value      : RW_Section_NotImplemented,
    RWSectionType.rwID_GEOMTXPLUGIN.value         : RW_Section_NotImplemented,
    RWSectionType.rwID_SYNTHCOREPLUGIN.value      : RW_Section_NotImplemented,
    RWSectionType.rwID_STQPPPLUGIN.value          : RW_Section_NotImplemented,
    RWSectionType.rwID_PARTPPPLUGIN.value         : RW_Section_NotImplemented,
    RWSectionType.rwID_COLLISPLUGIN.value         : RW_CollisionPlugin,
    RWSectionType.rwID_HANIMPLUGIN.value          : RW_HAnimPlugin,
    RWSectionType.rwID_USERDATAPLUGIN.value       : RW_UserDataPlugin,
    RWSectionType.rwID_MATERIALEFFECTSPLUGIN.value: RW_MaterialEffectsPlugin,
    RWSectionType.rwID_PARTICLESYSTEMPLUGIN.value : RW_Section_NotImplemented,
    RWSectionType.rwID_DMORPHPLUGIN.value         : RW_Section_NotImplemented,
    RWSectionType.rwID_PATCHPLUGIN.value          : RW_Section_NotImplemented,
    RWSectionType.rwID_TEAMPLUGIN.value           : RW_Section_NotImplemented,
    RWSectionType.rwID_CROWDPPPLUGIN.value        : RW_Section_NotImplemented,
    RWSectionType.rwID_MIPSPLITPLUGIN.value       : RW_Section_NotImplemented,
    RWSectionType.rwID_ANISOTPLUGIN.value         : RW_Section_NotImplemented,
    RWSectionType.rwID_GCNMATPLUGIN.value         : RW_Section_NotImplemented,
    RWSectionType.rwID_GPVSPLUGIN.value           : RW_Section_NotImplemented,
    RWSectionType.rwID_XBOXMATPLUGIN.value        : RW_Section_NotImplemented,
    RWSectionType.rwID_MULTITEXPLUGIN.value       : RW_Section_NotImplemented,
    RWSectionType.rwID_CHAINPLUGIN.value          : RW_Section_NotImplemented,
    RWSectionType.rwID_TOONPLUGIN.value           : RW_Section_NotImplemented,
    RWSectionType.rwID_PTANKPLUGIN.value          : RW_Section_NotImplemented,
    RWSectionType.rwID_PRTSTDPLUGIN.value         : RW_Section_NotImplemented,
    RWSectionType.rwID_PDSPLUGIN.value            : RW_Section_NotImplemented,
    RWSectionType.rwID_PRTADVPLUGIN.value         : RW_Section_NotImplemented,
    RWSectionType.rwID_NORMMAPPLUGIN.value        : RW_Section_NotImplemented,
    RWSectionType.rwID_ADCPLUGIN.value            : RW_Section_NotImplemented,
    RWSectionType.rwID_UVANIMPLUGIN.value         : RW_Section_NotImplemented,
    RWSectionType.rwID_CHARSEPLUGIN.value         : RW_Section_NotImplemented,
    RWSectionType.rwID_NOHSWORLDPLUGIN.value      : RW_Section_NotImplemented,
    RWSectionType.rwID_IMPUTILPLUGIN.value        : RW_Section_NotImplemented,
    RWSectionType.rwID_SLERPPLUGIN.value          : RW_Section_NotImplemented,
    RWSectionType.rwID_OPTIMPLUGIN.value          : RW_Section_NotImplemented,
    RWSectionType.rwID_TLWORLDPLUGIN.value        : RW_Section_NotImplemented,
    RWSectionType.rwID_DATABASEPLUGIN.value       : RW_Section_NotImplemented,
    RWSectionType.rwID_RAYTRACEPLUGIN.value       : RW_Section_NotImplemented,
    RWSectionType.rwID_RAYPLUGIN.value            : RW_Section_NotImplemented,
    RWSectionType.rwID_LIBRARYPLUGIN.value        : RW_Section_NotImplemented,
    RWSectionType.rwID_2DPLUGIN.value             : RW_Section_NotImplemented,
    RWSectionType.rwID_TILERENDPLUGIN.value       : RW_Section_NotImplemented,
    RWSectionType.rwID_JPEGIMAGEPLUGIN.value      : RW_Section_NotImplemented,
    RWSectionType.rwID_TGAIMAGEPLUGIN.value       : RW_Section_NotImplemented,
    RWSectionType.rwID_GIFIMAGEPLUGIN.value       : RW_Section_NotImplemented,
    RWSectionType.rwID_QUATPLUGIN.value           : RW_Section_NotImplemented,
    RWSectionType.rwID_SPLINEPVSPLUGIN.value      : RW_Section_NotImplemented,
    RWSectionType.rwID_MIPMAPPLUGIN.value         : RW_Section_NotImplemented,
    RWSectionType.rwID_MIPMAPKPLUGIN.value        : RW_Section_NotImplemented,
    RWSectionType.rwID_2DFONT.value               : RW_Section_NotImplemented,
    RWSectionType.rwID_INTSECPLUGIN.value         : RW_Section_NotImplemented,
    RWSectionType.rwID_TIFFIMAGEPLUGIN.value      : RW_Section_NotImplemented,
    RWSectionType.rwID_PICKPLUGIN.value           : RW_Section_NotImplemented,
    RWSectionType.rwID_BMPIMAGEPLUGIN.value       : RW_Section_NotImplemented,
    RWSectionType.rwID_RASIMAGEPLUGIN.value       : RW_Section_NotImplemented,
    RWSectionType.rwID_SKINFXPLUGIN.value         : RW_Section_NotImplemented,
    RWSectionType.rwID_VCATPLUGIN.value           : RW_Section_NotImplemented,
    RWSectionType.rwID_2DPATH.value               : RW_Section_NotImplemented,
    RWSectionType.rwID_2DBRUSH.value              : RW_Section_NotImplemented,
    RWSectionType.rwID_2DOBJECT.value             : RW_Section_NotImplemented,
    RWSectionType.rwID_2DSHAPE.value              : RW_Section_NotImplemented,
    RWSectionType.rwID_2DSCENE.value              : RW_Section_NotImplemented,
    RWSectionType.rwID_2DPICKREGION.value         : RW_Section_NotImplemented,
    RWSectionType.rwID_2DOBJECTSTRING.value       : RW_Section_NotImplemented,
    RWSectionType.rwID_2DANIMPLUGIN.value         : RW_Section_NotImplemented,
    RWSectionType.rwID_2DANIM.value               : RW_Section_NotImplemented,
    RWSectionType.rwID_2DKEYFRAME.value           : RW_Section_NotImplemented,
    RWSectionType.rwID_2DMAESTRO.value            : RW_Section_NotImplemented,
    RWSectionType.rwID_BARYCENTRIC.value          : RW_Section_NotImplemented,
    RWSectionType.rwID_PITEXDICTIONARYTK.value    : RW_Section_NotImplemented,
    RWSectionType.rwID_TOCTOOLKIT.value           : RW_Section_NotImplemented,
    RWSectionType.rwID_TPLTOOLKIT.value           : RW_Section_NotImplemented,
    RWSectionType.rwID_ALTPIPETOOLKIT.value       : RW_Section_NotImplemented,
    RWSectionType.rwID_ANIMTOOLKIT.value          : RW_Section_NotImplemented,
    RWSectionType.rwID_SKINSPLITTOOKIT.value      : RW_Section_NotImplemented,
    RWSectionType.rwID_CMPKEYTOOLKIT.value        : RW_Section_NotImplemented,
    RWSectionType.rwID_GEOMCONDPLUGIN.value       : RW_Section_NotImplemented,
    RWSectionType.rwID_WINGPLUGIN.value           : RW_Section_NotImplemented,
    RWSectionType.rwID_GENCPIPETOOLKIT.value      : RW_Section_NotImplemented,
    RWSectionType.rwID_LTMAPCNVTOOLKIT.value      : RW_Section_NotImplemented,
    RWSectionType.rwID_FILESYSTEMPLUGIN.value     : RW_Section_NotImplemented,
    RWSectionType.rwID_DICTTOOLKIT.value          : RW_Section_NotImplemented,
    RWSectionType.rwID_UVANIMLINEAR.value         : RW_Section_NotImplemented,
    RWSectionType.rwID_UVANIMPARAM.value          : RW_Section_NotImplemented,
    RWSectionType.rwID_BINMESHPLUGIN.value        : RW_BinMeshPlugin,
    RWSectionType.rwID_NATIVEDATAPLUGIN.value     : RW_Section_NotImplemented,

    # RWA - RenderWare Audio
    RWSectionType.rwaID_WAVEDICT.value: RW_WaveDict,
    RWSectionType.rwaID_WAVEDICT_DICT.value: RW_WaveDict_Dict,
    RWSectionType.rwaID_WAVEDICT_WAVE.value: RW_WaveDict_Wave,
    RWSectionType.rwaID_WAVE.value: RWA_Wave,
    RWSectionType.rwaID_WAVESTRUCT.value: RWA_WaveStruct,
    RWSectionType.rwaID_WAVEDATA.value: RWA_WaveData,
    RWSectionType.rwaID_STREAM.value: RWA_Stream,
    RWSectionType.rwaID_STREAM_HDR.value: RWA_Stream_Header,
    RWSectionType.rwaID_STREAM_DATA.value: RWA_Stream_Data,
    # ---

    # ZModeler
    RWSectionType.rwID_ZModeler_ZModelerLock.value: RW_Section_NotImplemented,

    # Rockstar
    RWSectionType.rwID_rockstar_Frame.value             : RW_Rockstar_Frame,
    RWSectionType.rwID_rockstar_ReflectionMaterial.value: RW_Rockstar_ReflectionMaterial,
    RWSectionType.rwID_rockstar_SpecularMaterial.value  : RW_Rockstar_SpecularMaterial,
    RWSectionType.rwID_rockstar_Breakable.value         : RW_Section_NotImplemented,

    # TFB
    0x800000D4: RW_TFB_SectorExtD4, # found on atomic world sector    NO READER IN PC VERSION
    0x800000FE: RW_TFB_SectorExtFE, # found on atomic world sector: per-vertex animation weights
    0x800000B0: RW_TFB_WorldExtB0, # found on world: vertex animation definitions
    0x800000F6: RW_TFB_TFBMaterial, # found on material (in world)
    0x800000ED: RW_Section_NotImplemented, # found on atomic                 NO READER IN PC VERSION
    0x800000FD: RW_Section_NotImplemented, # found on atomic
    0x800000B1: RW_Section_NotImplemented, # found on clump
    0x800000DD: RW_TFB_TFBTextureExt1, # found on Raster / Texture       NO READER IN PC VERSION
}
# fmt: on

__all__ = [
    "SECTION_REGISTRY",
    "RWA_Stream",
    "RWA_StreamSegment",
    "RWA_Stream_Data",
    "RWA_Stream_Header",
    "RWA_Wave",
    "RWA_WaveData",
    "RWA_WaveStruct",
    "RW_AnimAnimation",
    "RW_Atomic",
    "RW_AtomicSector",
    "RW_BinMeshPlugin",
    "RW_Camera",
    "RW_Clump",
    "RW_Extension",
    "RW_FrameList",
    "RW_Geometry",
    "RW_GeometryList",
    "RW_Material",
    "RW_MaterialEffectsPlugin",
    "RW_MaterialList",
    "RW_PlaneSector",
    "RW_RightToRender",
    "RW_SkinPlugin",
    "RW_SkyMipmapVal",
    "RW_String",
    "RW_Texture",
    "RW_TextureDictionary",
    "RW_TextureNative",
    "RW_TFB_SectorExtD4",
    "RW_TFB_SectorExtFE",
    "RW_TFB_TFBMaterial",
    "RW_TFB_WorldExtB0",
    "RW_UserDataPlugin",
    # RWA - RenderWare Audio
    "RW_WaveDict",
    "RW_WaveDict_Dict",
    "RW_WaveDict_Wave",
    "RW_World",
]
