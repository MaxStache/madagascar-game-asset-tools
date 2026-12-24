"""TFB world extension 0x800000B0: vertex animation definitions.

Reverse-engineered from the PC Game.exe stream read callback FUN_0045fd10:

    u32 version
    < v2: u32 unknown04
    v2 (FUN_0045fae0): u32 unknown04, u32 count, count x TFBVertexAnimation
    v3 (FUN_0045fc40): v2 + u32 numMatrices, numMatrices x (4 x 3 f32)

TFBVertexAnimation (FUN_00459d30), cumulative by version:
    v1 (FUN_00459950): u32 unknown08, u32 animType, u32 unknown10,
                       f32 unknown18, u32 unknown1C, tfb string name,
                       u32 n, n x 5 f32 keys
    v2 (FUN_00459b00): + 12 f32
    v3 (FUN_00459c30): + 1 f32
    v4 (FUN_00459c70): + 2 f32
    v5 (FUN_00459cc0): + 2 f32 + u32

Per-vertex weights live in the sector extension 0x800000FE; this chunk holds
no vertex or sector indices.
"""

import io
from dataclasses import dataclass, field
from typing import BinaryIO, override

from madformats.lib.parser import Parser
from madformats.lib.rw_basics import RW_Section, RWHeader, expect_chunk_type_or_raise
from madformats.lib.writer import write_f32, write_u32
from madformats.sections.TFB.tfbshared import (
    TFB_V1,
    TFB_V2,
    TFB_V3,
    TFB_V4,
    TFB_V5,
    read_tfb_string,
    write_tfb_string,
)

CHUNK_ID = 0x800000B0

_EXTRA_FLOATS = {TFB_V2: 0, TFB_V3: 1, TFB_V4: 2, TFB_V5: 2}


@dataclass
class TFBVertexAnimation:
    version: int = TFB_V5
    unknown08: int = 0
    animType: int = 0
    unknown10: int = 0
    unknown18: float = 0.0
    unknown1C: int = 0
    name: bytes = b""
    keys: list[tuple[float, float, float, float, float]] = field(default_factory=list)
    params: list[float] = field(default_factory=list)  # 12 floats, v2+
    extraFloats: list[float] = field(default_factory=list)  # 0..2 floats, v3+
    unknown70: int = 0  # v5 only

    @classmethod
    def read(cls, parser: Parser) -> "TFBVertexAnimation":
        a = cls(version=parser.readUint32())
        if not (TFB_V1 <= a.version <= TFB_V5):
            return a
        a.unknown08 = parser.readUint32()
        a.animType = parser.readUint32()
        a.unknown10 = parser.readUint32()
        a.unknown18 = parser.readFloat()
        a.unknown1C = parser.readUint32()
        a.name = read_tfb_string(parser)
        n = parser.readInt32()
        a.keys = [
            tuple(parser.readFloat() for _ in range(5))  # type: ignore[misc]
            for _ in range(max(n, 0))
        ]
        if a.version >= TFB_V2:
            a.params = [parser.readFloat() for _ in range(12)]
            a.extraFloats = [
                parser.readFloat() for _ in range(_EXTRA_FLOATS[a.version])
            ]
        if a.version == TFB_V5:
            a.unknown70 = parser.readUint32()
        return a

    def write(self, f: BinaryIO) -> None:
        write_u32(f, self.version)
        if not (TFB_V1 <= self.version <= TFB_V5):
            return
        write_u32(f, self.unknown08)
        write_u32(f, self.animType)
        write_u32(f, self.unknown10)
        write_f32(f, self.unknown18)
        write_u32(f, self.unknown1C)
        write_tfb_string(f, self.name)
        write_u32(f, len(self.keys))
        for key in self.keys:
            for v in key:
                write_f32(f, v)
        if self.version >= TFB_V2:
            if len(self.params) != 12:
                raise ValueError("TFBVertexAnimation.params needs 12 floats")
            for v in self.params:
                write_f32(f, v)
            if len(self.extraFloats) != _EXTRA_FLOATS[self.version]:
                raise ValueError("TFBVertexAnimation.extraFloats has wrong length")
            for v in self.extraFloats:
                write_f32(f, v)
        if self.version == TFB_V5:
            write_u32(f, self.unknown70)


@dataclass
class RW_TFB_WorldExtB0(RW_Section):
    header: RWHeader = field(default_factory=RWHeader)

    version: int = TFB_V3
    unknown04: int = 0
    animations: list[TFBVertexAnimation] = field(default_factory=list)
    matrices: list[list[float]] = field(default_factory=list)  # each 12 floats

    trailing: bytes = field(default=b"", repr=False)

    @classmethod
    @override
    def read(
        cls, parser: Parser, parent: RW_Section | None = None
    ) -> "RW_TFB_WorldExtB0":
        ext = cls()
        ext.header = RWHeader.read(parser)
        expect_chunk_type_or_raise(ext.header, CHUNK_ID, "RW_TFB_WorldExtB0")
        p = Parser(parser.readBytes(ext.header.size))

        ext.version = p.readUint32()
        if ext.version <= TFB_V3:
            ext.unknown04 = p.readUint32()
        if ext.version in (TFB_V2, TFB_V3):
            count = p.readInt32()
            ext.animations = [TFBVertexAnimation.read(p) for _ in range(max(count, 0))]
        if ext.version == TFB_V3:
            n = p.readInt32()
            ext.matrices = [
                [p.readFloat() for _ in range(12)] for _ in range(max(n, 0))
            ]
        ext.trailing = p.readRemaining()
        return ext

    @override
    def write(self, f: BinaryIO, stamp: int, parent: RW_Section | None = None):
        buf = io.BytesIO()
        write_u32(buf, self.version)
        if self.version <= TFB_V3:
            write_u32(buf, self.unknown04)
        if self.version in (TFB_V2, TFB_V3):
            write_u32(buf, len(self.animations))
            for anim in self.animations:
                anim.write(buf)
        if self.version == TFB_V3:
            write_u32(buf, len(self.matrices))
            for m in self.matrices:
                for v in m:
                    write_f32(buf, v)
        buf.write(self.trailing)
        f.write(RWHeader(type=CHUNK_ID, size=buf.tell(), library_id_stamp=stamp).pack())
        f.write(buf.getvalue())
