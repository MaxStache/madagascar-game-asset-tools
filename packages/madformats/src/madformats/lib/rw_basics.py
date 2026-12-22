import io
import struct
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any, BinaryIO, override

from madformats.lib.parser import Parser
from madformats.lib.rwConstants import (
    DEFAULT_VERSION_STAMP,
    RWSectionType,
    strfunc_func,
)


def write_u8(f: BinaryIO, v: int):
    f.write(struct.pack("<B", v))


def write_u16(f: BinaryIO, v: int):  # type: ignore
    f.write(struct.pack("<H", v))


def write_u32(f: BinaryIO, v: int):
    f.write(struct.pack("<I", v))


def write_s32(f: BinaryIO, v: int):
    f.write(struct.pack("<i", v))


def write_f32(f: BinaryIO, v: float):
    f.write(struct.pack("<f", v))


def write_bytes(f: BinaryIO, data: bytes):  # type: ignore
    f.write(data)


def _read_fixed_string(f: BinaryIO, length: int) -> str:  # type: ignore
    raw = f.read(length)
    null = raw.find(b"\x00")
    return (raw[:null] if null >= 0 else raw).decode("ascii", errors="replace")


def _write_fixed_string(f: BinaryIO, s: str, length: int):  # type: ignore
    encoded = s.encode("ascii", errors="replace")[: length - 1]
    f.write(encoded + b"\x00" * (length - len(encoded)))


def _write_header(f: BinaryIO, chunk_type: int, size: int, stamp: int):  # type: ignore
    f.write(struct.pack("<III", chunk_type, size, stamp))


class RwBool:
    """A 32-bit RenderWare boolean: 0 is false, anything else is true.

    Keeps the raw value so it is written back unchanged, e.g. global.stream
    stores true as 0xFFFFFFFF. Comparisons only look at true/false, use `.raw`
    to compare the stored value. Treat instances as immutable.
    """

    __slots__ = ("raw",)

    raw: int

    def __init__(self, value: "int | bool | RwBool" = 0) -> None:
        self.raw = int(value) & 0xFFFFFFFF

    def __bool__(self) -> bool:
        return self.raw != 0

    def __index__(self) -> int:
        return self.raw

    @override
    def __eq__(self, other: object) -> bool:
        if isinstance(other, (bool, RwBool)):
            return bool(self) == bool(other)
        return NotImplemented

    @override
    def __hash__(self) -> int:
        return hash(bool(self))

    @override
    def __repr__(self) -> str:
        if self.raw in (0, 1):
            return str(bool(self))
        return f"{bool(self)} ({self.raw:#010x})"

    def to_json(self) -> bool | int:
        """A plain bool for 0 and 1, otherwise the raw value so it isn't lost."""
        return bool(self) if self.raw in (0, 1) else self.raw


@dataclass
class RW_Triangle:
    vertex1: int = 0  # uint16
    vertex2: int = 0  # uint16
    vertex3: int = 0  # uint16
    materialIndex: int = 0  # uint16


@dataclass
class RW_GeometryTriangle:
    vertex2: int = 0  # uint16
    vertex1: int = 0  # uint16
    materialIndex: int = 0  # uint16
    vertex3: int = 0  # uint16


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


def versionHex_to_string(value: int) -> str:
    h = f"{value:X}"

    major = h[0]
    minor = h[1]
    revision = h[2:-2] or "0"
    build = h[-2:]

    return f"{int(major, 16)}.{int(minor, 16)}.{int(revision, 16)}.{int(build, 16):02}"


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
        version_str = versionHex_to_string(version)
        return version_str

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


class RW_Axis_Type(IntEnum):
    """These specific numbers aren't arbitrary,
    they're byte offsets into an RwV3d struct,
    which is just three consecutive floats {x, y, z} at offsets 0, 4, and 8.
    So the engine can use type directly to index the relevant coordinate of a point
    (that's what the GETCOORD macro in the headers does).
    You can see self in the whitepaper's iterator example: partition->type = 4;
    /* the y-axis */.

    REFRENCE TO: RenderWare Whitepapers - worlds.pdf
    """

    rwPLANE_X = 0
    rwPLANE_Y = 4
    rwPLANE_Z = 8


@dataclass(slots=True)
class RwV3d:
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0

    @classmethod
    def read(cls, parser: Parser) -> "RwV3d":
        return cls(
            x=parser.readFloat(),
            y=parser.readFloat(),
            z=parser.readFloat(),
        )

    def write(self, f: BinaryIO):
        write_f32(f, self.x)
        write_f32(f, self.y)
        write_f32(f, self.z)

    def __iter__(self):
        return iter((self.x, self.y, self.z))


RW_ZERO_3D_VECTOR = RwV3d()


@dataclass(slots=True)
class RwV4d:
    x: float = field(default=0.0)
    y: float = field(default=0.0)
    z: float = field(default=0.0)
    w: float = field(default=0.0)

    @classmethod
    def read(cls, parser: Parser) -> "RwV4d":
        return cls(
            x=parser.readFloat(),
            y=parser.readFloat(),
            z=parser.readFloat(),
            w=parser.readFloat(),
        )

    def write(self, f: BinaryIO):
        write_f32(f, self.x)
        write_f32(f, self.y)
        write_f32(f, self.z)
        write_f32(f, self.w)

    def __iter__(self):
        return iter((self.x, self.y, self.z, self.w))


@dataclass()
class RWColor32:
    r: int = 0  # u8
    g: int = 0  # u8
    b: int = 0  # u8
    a: int = 0  # u8

    @staticmethod
    def read(parser: Parser) -> "RWColor32":
        return RWColor32(
            r=parser.readUint8(),
            g=parser.readUint8(),
            b=parser.readUint8(),
            a=parser.readUint8(),
        )

    def write(self, f: BinaryIO):
        write_u8(f, self.r)
        write_u8(f, self.g)
        write_u8(f, self.b)
        write_u8(f, self.a)

    @staticmethod
    def from_int(i: int) -> "RWColor32":
        b = i.to_bytes(
                4, "little", signed=True
            )
        return RWColor32(
            b[0] & 0xFF,
            b[1] & 0xFF,
            b[2] & 0xFF,
            b[3] & 0xFF
        )

    def to_int(self) -> int:
        b = bytes((self.r & 0xFF, self.g & 0xFF, self.b & 0xFF, self.a & 0xFF))
        return int.from_bytes(b, "little", signed=True)

@dataclass()
class RWSphere:
    location: RwV3d = field(default_factory=RwV3d)
    radius: float = 0.0

    @staticmethod
    def read(parser: Parser) -> "RWSphere":
        return RWSphere(location=RwV3d.read(parser), radius=parser.readFloat())

    def write(self, f: BinaryIO):
        self.location.write(f)
        write_f32(f, self.radius)


@dataclass
class RW_UV:
    u: float = 0.0
    v: float = 0.0


class RW_Vector2:
    x: float = 0.0
    y: float = 0.0


@dataclass
class RW_Matrix2x3:
    right: RwV3d = field(default_factory=RwV3d)
    up: RwV3d = field(default_factory=RwV3d)

    def write(self, f: BinaryIO):
        self.right.write(f)
        self.up.write(f)

    @classmethod
    def read(cls, parser: Parser) -> "RW_Matrix2x3":
        return cls(
            right=RwV3d.read(parser),
            up=RwV3d.read(parser),
        )


@dataclass
class RW_Matrix3x3:
    right: RwV3d = field(default_factory=RwV3d)
    up: RwV3d = field(default_factory=RwV3d)
    at: RwV3d = field(default_factory=RwV3d)

    def write(self, f: BinaryIO):
        self.right.write(f)
        self.up.write(f)
        self.at.write(f)

    @classmethod
    def read(cls, parser: Parser) -> "RW_Matrix3x3":
        return cls(
            right=RwV3d.read(parser),
            up=RwV3d.read(parser),
            at=RwV3d.read(parser),
        )

    @override
    def __repr__(self):
        return f"RW_Matrix3x3({self.right}, {self.up}, {self.at})"


@dataclass
class RwMatrixFlags:
    rwMATRIXTYPENORMAL: bool = False  # 0x1: axes are unit length (no scale)
    rwMATRIXTYPEORTHOGONAL: bool = False  # 0x2: axes are perpendicular
    rwMATRIXINTERNALIDENTITY: bool = False  # 0x20000: matrix is exactly identity

    @property
    def rwMATRIXTYPEORTHONORMAL(self) -> bool:
        return self.rwMATRIXTYPENORMAL and self.rwMATRIXTYPEORTHOGONAL

    @rwMATRIXTYPEORTHONORMAL.setter
    def rwMATRIXTYPEORTHONORMAL(self, value: bool) -> None:
        self.rwMATRIXTYPENORMAL = value
        self.rwMATRIXTYPEORTHOGONAL = value

    @classmethod
    def decode(cls, value: int) -> "RwMatrixFlags":
        return cls(
            rwMATRIXTYPENORMAL=bool(value & 0x00000001),
            rwMATRIXTYPEORTHOGONAL=bool(value & 0x00000002),
            rwMATRIXINTERNALIDENTITY=bool(value & 0x00020000),
        )

    def encode(self) -> int:
        v = 0
        if self.rwMATRIXTYPENORMAL:
            v |= 0x00000001
        if self.rwMATRIXTYPEORTHOGONAL:
            v |= 0x00000002
        if self.rwMATRIXINTERNALIDENTITY:
            v |= 0x00020000
        return v


@dataclass
class RwMatrix:
    right: RwV3d = field(default_factory=RwV3d)
    flags: RwMatrixFlags = field(default_factory=RwMatrixFlags)
    up: RwV3d = field(default_factory=RwV3d)
    at: RwV3d = field(default_factory=RwV3d)
    pos: RwV3d = field(default_factory=RwV3d)

    def write(self, f: BinaryIO):
        self.right.write(f)
        write_u32(f, self.flags.encode())
        self.up.write(f)
        write_u32(f, 0)
        self.at.write(f)
        write_u32(f, 0)
        self.pos.write(f)
        write_u32(f, 1)

    @classmethod
    def read(cls, parser: Parser) -> "RwMatrix":
        right = RwV3d.read(parser)
        flags = parser.readUint32()
        up = RwV3d.read(parser)
        _ = parser.readUint32()
        at = RwV3d.read(parser)
        _ = parser.readUint32()
        pos = RwV3d.read(parser)
        _ = parser.readUint32()  # should be 1

        return cls(
            right=right,
            flags=RwMatrixFlags.decode(flags),
            up=up,
            at=at,
            pos=pos,
        )

    def getTranslation(self) -> RwV3d:
        return self.pos

    def translate(self, x: float, y: float, z: float) -> None:
        self.pos.x += x
        self.pos.y += y
        self.pos.z += z

    @override
    def __repr__(self):
        return f"RwMatrix(\n{self.right},\n {self.up},\n {self.at},\n {self.pos}, flags={self.flags})"

    def to_dict(self) -> dict[str, Any]:
        return {
            "flags": self.flags,
            "right": {
                "x": self.right.x,
                "y": self.right.y,
                "z": self.right.z,
            },
            "up": {
                "x": self.up.x,
                "y": self.up.y,
                "z": self.up.z,
            },
            "at": {
                "x": self.at.x,
                "y": self.at.y,
                "z": self.at.z,
            },
            "pos": {
                "x": self.pos.x,
                "y": self.pos.y,
                "z": self.pos.z,
            },
        }

    @staticmethod
    def from_dict(content: dict[str, Any]) -> "RwMatrix":
        right = content.get("right", {})
        up = content.get("up", {})
        at = content.get("at", {})
        pos = content.get("pos", {})

        return RwMatrix(
            flags=content.get("flags", 0),
            right=RwV3d(
                x=right.get("x", 0.0),
                y=right.get("y", 0.0),
                z=right.get("z", 0.0),
            ),
            up=RwV3d(
                x=up.get("x", 0.0),
                y=up.get("y", 0.0),
                z=up.get("z", 0.0),
            ),
            at=RwV3d(
                x=at.get("x", 0.0),
                y=at.get("y", 0.0),
                z=at.get("z", 0.0),
            ),
            pos=RwV3d(
                x=pos.get("x", 0.0),
                y=pos.get("y", 0.0),
                z=pos.get("z", 0.0),
            ),
        )

    @staticmethod
    def from_list(content: list[tuple[float, float, float, float]]) -> "RwMatrix":
        right = content[0]
        up = content[1]
        at = content[2]
        pos = content[3]

        return RwMatrix(
            right=RwV3d(
                x=right[0],
                y=right[1],
                z=right[2],
            ),
            up=RwV3d(
                x=up[0],
                y=up[1],
                z=up[2],
            ),
            at=RwV3d(
                x=at[0],
                y=at[1],
                z=at[2],
            ),
            pos=RwV3d(
                x=pos[0],
                y=pos[1],
                z=pos[2],
            ),
        )

    def pack(self) -> bytes:
        buf = io.BytesIO()
        self.write(buf)
        return buf.getvalue()

    def __iter__(self):
        return iter((self.right, self.up, self.at, self.pos))


def expect_chunk_type_or_raise(
    header: RWHeader,
    expected_type: int,
    error: str = "Wrong Chunk Type",
):
    if header.type != expected_type:
        raise ValueError(
            f"{error}: expected 0x{expected_type:02X}, got 0x{header.type:02X} ({int(header.type)})",
        )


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


@dataclass
class RW_Frame:
    """https://gtamods.com/wiki/Frame_List_(RW_Section)"""

    rotation_matrix: RW_Matrix3x3 = field(default_factory=RW_Matrix3x3)
    position: RwV3d = field(default_factory=RwV3d)
    parent_idx: int = -1  # s32
    matrix_flags: int = 0  # u32 - see https://gtamods.com/wiki/Talk:Frame_List_(RW_Section)#Flags_under_Frame_Data

    @staticmethod
    def read(parser: Parser) -> "RW_Frame":
        frame = RW_Frame()
        frame.rotation_matrix = RW_Matrix3x3.read(parser)
        frame.position = RwV3d.read(parser)
        frame.parent_idx = parser.readInt32()
        frame.matrix_flags = parser.readUint32()

        return frame

    def write(self, f: BinaryIO):
        self.rotation_matrix.write(f)
        self.position.write(f)
        write_s32(f, self.parent_idx)
        write_u32(f, self.matrix_flags)
