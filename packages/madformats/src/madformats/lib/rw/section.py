from dataclasses import dataclass, field
from typing import BinaryIO, override

from madformats.lib.parser import Parser
from madformats.lib.rw.chunk import RWHeader
from madformats.lib.rwConstants import RWSectionType


@dataclass
class RW_Section:
    header: RWHeader = field(default_factory=RWHeader)

    @classmethod
    def read(cls, parser: Parser, parent: "RW_Section | None" = None) -> "RW_Section":
        raise NotImplementedError("[read] This section type is not implemented yet.")

    def write(
        self,
        f: BinaryIO,
        stamp: int,
        parent: "RW_Section | None" = None,
    ) -> None:
        raise NotImplementedError("[write] This section type is not implemented yet.")


@dataclass
class RW_Section_NotImplemented(RW_Section):
    header: RWHeader = field(default_factory=RWHeader)

    raw_data: bytes = b""  # header.payload_size

    @classmethod
    @override
    def read(
        cls,
        parser: Parser,
        parent: RW_Section | None = None,
    ) -> "RW_Section_NotImplemented":
        sni = cls(RWHeader.read(parser))

        sni.raw_data = parser.readBytes(sni.header.size)

        return sni

    @override
    def write(self, f: BinaryIO, stamp: int, parent: RW_Section | None = None):
        rw_header = RWHeader(
            type=self.header.type,
            size=len(self.raw_data),
            library_id_stamp=stamp,
        )
        f.write(rw_header.pack())
        f.write(self.raw_data)

    @override
    def __repr__(self):
        output = f"RW_Section_NotImplemented(type={hex(self.header.type)}, size={self.header.size}, library_id_stamp={hex(self.header.library_id_stamp or 0)}, version={hex(self.header.version)}, build={self.header.build})"

        output += f"\n# raw_data: {len(self.raw_data)} bytes"

        if self.header.type == 0x1:
            output += "\n# This is a struct, parsing is implemented on parent"

        return output

    def __init__(self, header: RWHeader):
        self.header = header

        try:
            secname = RWSectionType(self.header.type).name
        except ValueError:
            secname = "Unknown"

        print(
            "\033[93m"
            + "======================= Warning =======================\n"
            + "Section parser not implemented. (or mapped)\n"
            + f" Type : {self.header.type:#06x} ({secname})\n"
            + "\n"
            + " Data will be preserved:\n"
            + "   • header -> self.header\n"
            + "   • payload -> self.raw_data\n"
            + "\n"
            + " To add support, create a parser in formats/sections.\n"
            + "(or add existing one to \n       formats/sections/__init__.py - SECTION_REGISTRY)\n"
            + "\033[0m",
        )
