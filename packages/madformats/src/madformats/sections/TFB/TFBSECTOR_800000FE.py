"""TFB atomic-sector extension 0x800000FE: per-vertex animation weights.

Reverse-engineered from the PC Game.exe stream read callback FUN_004603f0:

    u32 version
    v2 (0x0F0F0002): u32 unknown04, u32 unknown08
    v3 (0x0F0F0003, FUN_00460300):
        u32 unknown04
        u32 sectorFlags          bit 0: sector has triangles; bits 1/2 seen on
                                 a few sectors (values 3 and 5), meaning unknown
        u32 count
        count x TFBVertexWeightSet (FUN_0045a300):
            u32 version          0x0F0F0001
            u32 unknown04
            u32 animId           0..5, presumably the index of a world 0x800000B0
                                 animation; sets may be empty
            u32 n
            n x (u32 vertexIndex, f32 weight)   (FUN_00459eb0)

``vertexIndex`` is local to the owning sector, so re-sectoring must remap it.
"""

import io
from dataclasses import dataclass, field
from typing import BinaryIO, override

from madformats.lib.parser import Parser
from madformats.lib.rw_basics import RW_Section, RWHeader, expect_chunk_type_or_raise
from madformats.lib.writer import write_f32, write_u32
from madformats.sections.TFB.tfbshared import TFB_V1, TFB_V2, TFB_V3

CHUNK_ID = 0x800000FE


@dataclass
class TFBVertexWeightSet:
    version: int = TFB_V1
    unknown04: int = 0
    animId: int = 0
    vertexIndices: list[int] = field(default_factory=list)
    weights: list[float] = field(default_factory=list)

    @classmethod
    def read(cls, parser: Parser) -> "TFBVertexWeightSet":
        s = cls(
            version=parser.readUint32(),
            unknown04=parser.readUint32(),
            animId=parser.readUint32(),
        )
        n = parser.readUint32()
        for _ in range(n):
            s.vertexIndices.append(parser.readUint32())
            s.weights.append(parser.readFloat())
        return s

    def write(self, f: BinaryIO) -> None:
        if len(self.vertexIndices) != len(self.weights):
            raise ValueError("vertexIndices and weights differ in length")
        write_u32(f, self.version)
        write_u32(f, self.unknown04)
        write_u32(f, self.animId)
        write_u32(f, len(self.vertexIndices))
        for vi, w in zip(self.vertexIndices, self.weights):
            write_u32(f, vi)
            write_f32(f, w)

    @property
    def key(self) -> tuple[int, int, int]:
        """Identity of this set, independent of which vertices it covers."""
        return (self.version, self.unknown04, self.animId)


@dataclass
class RW_TFB_SectorExtFE(RW_Section):
    header: RWHeader = field(default_factory=RWHeader)

    version: int = TFB_V3
    unknown04: int = 0
    sectorFlags: int = 0  # v3; for v2 this is the second u32

    FLAG_HAS_GEOMETRY = 0x1
    weightSets: list[TFBVertexWeightSet] = field(default_factory=list)

    trailing: bytes = field(default=b"", repr=False)

    @classmethod
    @override
    def read(
        cls, parser: Parser, parent: RW_Section | None = None
    ) -> "RW_TFB_SectorExtFE":
        ext = cls()
        ext.header = RWHeader.read(parser)
        expect_chunk_type_or_raise(ext.header, CHUNK_ID, "RW_TFB_SectorExtFE")
        p = Parser(parser.readBytes(ext.header.size))

        ext.version = p.readUint32()
        if ext.version in (TFB_V2, TFB_V3):
            ext.unknown04 = p.readUint32()
            ext.sectorFlags = p.readUint32()
        if ext.version == TFB_V3:
            count = p.readUint32()
            ext.weightSets = [TFBVertexWeightSet.read(p) for _ in range(count)]
        ext.trailing = p.readRemaining()
        return ext

    @override
    def write(self, f: BinaryIO, stamp: int, parent: RW_Section | None = None):
        buf = io.BytesIO()
        write_u32(buf, self.version)
        if self.version in (TFB_V2, TFB_V3):
            write_u32(buf, self.unknown04)
            write_u32(buf, self.sectorFlags)
        if self.version == TFB_V3:
            write_u32(buf, len(self.weightSets))
            for ws in self.weightSets:
                ws.write(buf)
        buf.write(self.trailing)
        f.write(RWHeader(type=CHUNK_ID, size=buf.tell(), library_id_stamp=stamp).pack())
        f.write(buf.getvalue())
