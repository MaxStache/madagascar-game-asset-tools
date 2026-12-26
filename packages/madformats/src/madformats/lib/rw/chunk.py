import struct
from dataclasses import dataclass
from typing import Any, override

from madformats.lib.parser import Parser
from madformats.lib.rwConstants import DEFAULT_VERSION_STAMP


def library_id_unpack(libid: int) -> tuple[int, int]:
    """Unpack a RenderWare library ID stamp.

    Returns:
        (version, build)
        version is encoded as 0xVJNBB (e.g. 0x36003 = 3.6.0.3)
        build is a 16-bit build number

    version is encoded as follows:
        V: Major version
        J: Minor version
        N: Patch version
        BB: Binary revision

        -> For example, 0x36003 would be version 3.6.0.03 when V.J.N.BB

    """
    # if libid is None:
    #    return 0, 0

    libid &= 0xFFFFFFFF  # treat as RwUInt32

    if libid & 0xFFFF0000:
        version = ((libid >> 14) & 0x3FF00) + 0x30000 | ((libid >> 16) & 0x3F)
        build = libid & 0xFFFF
    else:
        version = libid << 8
        build = 0

    return version, build


@dataclass
class RWHeader:
    """if library_id_stamp is None DEFAULT_VERSION_STAMP is used"""

    type: int = 0
    size: int = 0
    library_id_stamp: int = DEFAULT_VERSION_STAMP

    BYTE_SIZE = 4 * 3  # 3 * 4 bytes

    @property
    def binSize(self):
        return 4 * 3  # 3 * 4 bytes

    def pack(self) -> bytes:
        return struct.pack("<III", self.type, self.size, self.library_id_stamp)

    @staticmethod
    def read(parser: Parser) -> "RWHeader":
        read_header = parser.readRWChunkHeader()
        # print(f"Read RWHeader: type=0x{read_header['id']:X}, size={read_header['size']}, version=0x{read_header['version']:X}")
        return RWHeader(
            type=read_header["id"],
            size=read_header["size"],
            library_id_stamp=read_header["version"],
        )

    @staticmethod
    def from_dict(content: dict[str, Any]) -> "RWHeader":
        return RWHeader(
            type=content.get("type", 0),
            size=content.get("size", 0),
            library_id_stamp=content.get("library_id_stamp", DEFAULT_VERSION_STAMP),
        )

    @staticmethod
    def peek(parser: Parser) -> "RWHeader":
        read_header = parser.peekRWChunkHeader()
        return RWHeader(
            type=read_header["id"],
            size=read_header["size"],
            library_id_stamp=read_header["version"],
        )

    @property
    def version(self) -> int:
        version, _build = library_id_unpack(self.library_id_stamp)
        return version

    @property
    def version_string(self) -> str:
        version, _build = library_id_unpack(self.library_id_stamp)

        h = f"{version:X}"

        major = h[0]
        minor = h[1]
        revision = h[2:-2] or "0"
        build = h[-2:]

        return (
            f"{int(major, 16)}.{int(minor, 16)}.{int(revision, 16)}.{int(build, 16):02}"
        )

    @property
    def build(self) -> int:
        _version, build = library_id_unpack(self.library_id_stamp)
        return build

    def print(self):
        print(self.__repr__())

    def __init__(
        self,
        type: int = 0,
        size: int = 0,
        library_id_stamp: int | None = None,
    ) -> None:
        self.type = type
        self.size = size
        self.library_id_stamp = (
            DEFAULT_VERSION_STAMP if library_id_stamp is None else library_id_stamp
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.type,
            "size": self.size,
            "library_id_stamp": self.library_id_stamp,
        }

    @override
    def __repr__(self):
        return f"RWHeader(type={hex(self.type)}, size={self.size}, library_id_stamp={hex(self.library_id_stamp or 0)}, version={hex(self.version)}, build={self.build})"


def expect_chunk_type_or_raise(
    header: RWHeader,
    expected_type: int,
    error: str = "Wrong Chunk Type",
):
    if header.type != expected_type:
        raise ValueError(
            f"{error}: expected 0x{expected_type:02X}, got 0x{header.type:02X} ({int(header.type)})",
        )
