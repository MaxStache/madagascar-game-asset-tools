import io
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any, BinaryIO, override

from madformats.lib.parser import Parser
from madformats.lib.writer import write_f32, write_u32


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
            flags=content.get("flags", RwMatrixFlags()),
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
