"""Serialise a WorldTemplate (and single RW chunks) to JSON-safe data.

Editors such as Blender keep the non-geometry parts of a world (material list,
world extension incl. TFB 0x800000B0, flags, stamp, ...) between import and
export. Everything is stored as the original chunk bytes, so the template comes
back bit-exact, independent of how the editor stores floats or integers.
"""

import base64
import io
import json
from typing import TypeVar

from madformats.lib.parser import Parser
from madformats.lib.rw_basics import RW_Section, RwV3d
from madformats.sections.EXTENSION_0003 import RW_Extension
from madformats.sections.MATERIAL_0007 import RW_Material
from madformats.sections.MATLIST_0008 import RW_MaterialList
from madformats.sections.shared.worldflags import RpWorldFlags
from madformats.sections.TFB.TFBSECTOR_800000D4 import RW_TFB_SectorExtD4
from madformats.worldbuild.model import WorldTemplate

FORMAT_VERSION = 1

T = TypeVar("T", bound=RW_Section)


def chunk_to_bytes(chunk: RW_Section, stamp: int) -> bytes:
    buf = io.BytesIO()
    chunk.write(buf, stamp)
    return buf.getvalue()


def chunk_from_bytes(cls: type[T], data: bytes) -> T:  # noqa: UP047 (runs on Python 3.11 in Blender 4.2)
    return cls.read(Parser(data, endian="little"))  # type: ignore[return-value]


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def unb64(text: str) -> bytes:
    return base64.b64decode(text.encode("ascii"))


def material_to_b64(material: RW_Material, stamp: int) -> str:
    return b64(chunk_to_bytes(material, stamp))


def material_from_b64(text: str) -> RW_Material:
    return chunk_from_bytes(RW_Material, unb64(text))


def _f32_bits(value: float) -> int:
    import struct

    return struct.unpack("<I", struct.pack("<f", value))[0]


def _bits_f32(bits: int) -> float:
    import struct

    return struct.unpack("<f", struct.pack("<I", bits))[0]


def template_to_dict(t: WorldTemplate) -> dict:
    o = t.inverse_origin
    return {
        "format": FORMAT_VERSION,
        "stamp": t.stamp,
        "world_flags": t.world_flags.encode(),
        "material_list": b64(chunk_to_bytes(t.material_list, t.stamp)),
        "world_extension": b64(chunk_to_bytes(t.world_extension, t.stamp)),
        # float bits: -0.0 and every other value survive JSON unchanged
        "inverse_origin": [_f32_bits(o.x), _f32_bits(o.y), _f32_bits(o.z)],
        "struct_size": t.struct_size,
        "is_collision": t.is_collision,
        "sector_matfx": t.sector_matfx,
        "d4": b64(chunk_to_bytes(t.d4, t.stamp)) if t.d4 is not None else None,
        "fe_version": t.fe_version,
        "fe_unknown04": t.fe_unknown04,
        "weight_order": [list(k) for k in t.weight_order],
    }


def template_from_dict(d: dict) -> WorldTemplate:
    if d.get("format") != FORMAT_VERSION:
        raise ValueError(f"unsupported world template format {d.get('format')!r}")
    x, y, z = (_bits_f32(b) for b in d["inverse_origin"])
    return WorldTemplate(
        stamp=d["stamp"],
        world_flags=RpWorldFlags.decode(d["world_flags"]),
        material_list=chunk_from_bytes(RW_MaterialList, unb64(d["material_list"])),
        world_extension=chunk_from_bytes(RW_Extension, unb64(d["world_extension"])),
        inverse_origin=RwV3d(x, y, z),
        struct_size=d["struct_size"],
        is_collision=d["is_collision"],
        sector_matfx=d["sector_matfx"],
        d4=chunk_from_bytes(RW_TFB_SectorExtD4, unb64(d["d4"])) if d["d4"] else None,
        fe_version=d["fe_version"],
        fe_unknown04=d["fe_unknown04"],
        weight_order=[tuple(k) for k in d["weight_order"]],  # type: ignore[misc]
    )


def template_to_json(t: WorldTemplate) -> str:
    return json.dumps(template_to_dict(t), separators=(",", ":"))


def template_from_json(text: str) -> WorldTemplate:
    return template_from_dict(json.loads(text))
