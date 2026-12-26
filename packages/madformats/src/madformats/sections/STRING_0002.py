import io
from dataclasses import dataclass, field
from typing import BinaryIO, override

from madformats.lib.parser import Parser
from madformats.lib.rw.chunk import RWHeader, expect_chunk_type_or_raise
from madformats.lib.rw.section import RW_Section
from madformats.lib.rwConstants import RWSectionType
from madformats.lib.utils import bytes_pad4


@dataclass
class RW_String(RW_Section):
    header: RWHeader = field(default_factory=RWHeader)
    content: str = ""  # header.payload_size

    @classmethod
    @override
    def read(cls, parser: Parser, parent: RW_Section | None = None) -> "RW_String":
        string = RW_String()

        string.header = RWHeader.read(parser)
        expect_chunk_type_or_raise(
            string.header,
            RWSectionType.rwID_STRING.value,
            "RW_String chunk type",
        )

        string.content = (
            parser.readBytes(string.header.size)
            .split(b"\x00", 1)[0]
            .decode("latin-1", errors="replace")
        )

        return string

    @override
    def write(self, f: BinaryIO, stamp: int, parent: RW_Section | None = None):
        buf = io.BytesIO()

        if not self.content.isascii():
            raise ValueError("Content can only contain ascii charactes (latin-1)")

        enc_string = bytes_pad4(
            self.content.encode("latin-1", errors="replace"),
        )
        buf.write(enc_string)

        rw_header = RWHeader(
            type=RWSectionType.rwID_STRING.value,
            size=len(buf.getvalue()),
            library_id_stamp=stamp,
        )
        f.write(rw_header.pack())
        f.write(buf.getvalue())
