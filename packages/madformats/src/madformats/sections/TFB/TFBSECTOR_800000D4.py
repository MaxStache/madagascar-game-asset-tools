"""TFB atomic-sector extension 0x800000D4.

The PC Game.exe registers no reader for this chunk. Every shipped BSP stores
``0x0F0F0003, 0, 0`` on every sector (empty or not), so it is kept verbatim.
"""

import io
from dataclasses import dataclass, field
from typing import BinaryIO, override

from madformats.lib.parser import Parser
from madformats.lib.rw_basics import RW_Section, RWHeader, expect_chunk_type_or_raise
from madformats.lib.writer import write_u32

CHUNK_ID = 0x800000D4


@dataclass
class RW_TFB_SectorExtD4(RW_Section):
    header: RWHeader = field(default_factory=RWHeader)

    version: int = 0x0F0F0003
    data: bytes = b"\x00" * 8

    @classmethod
    @override
    def read(
        cls, parser: Parser, parent: RW_Section | None = None
    ) -> "RW_TFB_SectorExtD4":
        ext = cls()
        ext.header = RWHeader.read(parser)
        expect_chunk_type_or_raise(ext.header, CHUNK_ID, "RW_TFB_SectorExtD4")
        payload = parser.readBytes(ext.header.size)
        ext.version = int.from_bytes(payload[:4], "little")
        ext.data = payload[4:]
        return ext

    @override
    def write(self, f: BinaryIO, stamp: int, parent: RW_Section | None = None):
        buf = io.BytesIO()
        write_u32(buf, self.version)
        buf.write(self.data)
        f.write(RWHeader(type=CHUNK_ID, size=buf.tell(), library_id_stamp=stamp).pack())
        f.write(buf.getvalue())
