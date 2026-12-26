from dataclasses import dataclass, field
from typing import Any, BinaryIO, override

from madformats.lib.parser import Parser
from madformats.lib.rw.chunk import RWHeader
from madformats.lib.rwConstants import RWSectionType, strfunc_func


@dataclass
class RW_StreamFunc:
    header: RWHeader = field(default_factory=RWHeader)

    @classmethod
    def read(cls, parser: Parser) -> "RW_StreamFunc":
        raise NotImplementedError(
            "[read] This string func type is not implemented yet.",
        )

    def write(self, f: BinaryIO, stamp: int) -> None:
        raise NotImplementedError(
            "[write] This string func type is not implemented yet.",
        )

    def to_dict(self) -> dict[str, Any]:
        raise NotImplementedError(
            "[to_dict] This string func type is not implemented yet.",
        )

    @classmethod
    def from_dict(cls, content: dict[str, Any]) -> "RW_StreamFunc":
        raise NotImplementedError(
            "[from_dict] This string func type is not implemented yet.",
        )

    @property
    def streamfunc(self) -> strfunc_func | None:
        return None


@dataclass
class RW_StreamFunc_NotImplemented(RW_StreamFunc):
    header: RWHeader = field(default_factory=RWHeader)

    raw_data: bytes = field(default_factory=bytes)  # header.payload_size

    @classmethod
    @override
    def read(cls, parser: Parser) -> "RW_StreamFunc_NotImplemented":
        sni = cls(RWHeader.read(parser))

        sni.raw_data = parser.readBytes(sni.header.size)

        return sni

    @override
    def write(self, f: BinaryIO, stamp: int):
        rw_header = RWHeader(
            type=self.header.type,
            size=len(self.raw_data),
            library_id_stamp=stamp,
        )
        f.write(rw_header.pack())
        f.write(self.raw_data)

    def __init__(self, header: RWHeader, raw_data: bytes = b""):
        self.header = header
        self.raw_data = raw_data

        try:
            secname = RWSectionType(self.header.type).name
        except ValueError:
            secname = "Unknown"

        print(
            "\033[93m"
            + "======================= Warning =======================\n"
            + "StrFunc parser not implemented. (or mapped)\n"
            + f" Type : {self.header.type:#06x} ({secname})\n"
            + "\033[0m",
        )

    @property
    @override
    def streamfunc(self):
        return strfunc_func(self.header.type)

    @override
    def to_dict(self) -> dict[str, Any]:
        return {
            "header": self.header.to_dict(),
            "raw_data": self.raw_data.hex(),
        }

    @classmethod
    @override
    def from_dict(cls, content: dict[str, Any]) -> "RW_StreamFunc":
        raw_data_hex = content.get("raw_data", "")

        header = RWHeader.from_dict(content.get("header", {}))

        raw_data = bytes.fromhex(raw_data_hex)

        return cls(header=header, raw_data=raw_data)
