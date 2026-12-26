import io
from dataclasses import dataclass, field
from typing import Any, BinaryIO, override

from madformats.lib.parser import Parser
from madformats.lib.rw.chunk import RWHeader, expect_chunk_type_or_raise
from madformats.lib.rw.streamfunc import RW_StreamFunc
from madformats.lib.rwConstants import MAKECHUNKID, RwVendor, strfunc_func
from madformats.lib.writer import write_u32  # pyright: ignore[reportUnusedImport] # noqa: F401


@dataclass
class RW_sf_NameHere(RW_StreamFunc):
    header: RWHeader = field(default_factory=RWHeader)

    @classmethod
    @override
    def read(cls, parser: Parser) -> "RW_sf_NameHere":
        sf_NameHere = cls()
        sf_NameHere.header = RWHeader.read(parser)
        expect_chunk_type_or_raise(
            sf_NameHere.header,
            MAKECHUNKID(
                RwVendor.CRITERIONRM, strfunc_func.sf_Reserved1.value
            ),  # TODO: REPLACE!
            "RW_sf_NameHere chunk type",
        )

        return sf_NameHere

    @override
    def write(self, f: BinaryIO, stamp: int):
        buf = io.BytesIO()

        # Writing here

        rw_header = RWHeader(
            type=MAKECHUNKID(
                RwVendor.CRITERIONRM, strfunc_func.sf_Reserved1.value
            ),  # TODO: REPLACE!
            size=len(buf.getvalue()),
            library_id_stamp=stamp,
        )
        f.write(rw_header.pack())
        f.write(buf.getvalue())

    @override
    def to_dict(self) -> dict[str, Any]:
        return {
            "header": self.header.to_dict(),
        }

    @classmethod
    @override
    def from_dict(cls, content: dict[str, Any]) -> "RW_StreamFunc":
        header = RWHeader.from_dict(content.get("header", {}))

        return cls(header=header)
