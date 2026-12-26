import struct
from dataclasses import dataclass
from typing import BinaryIO, override

from madformats.lib.parser import Parser
from madformats.lib.writer import write_u8


class RwBool:
    """A 32-bit RenderWare boolean (typedef RwInt32 RwBool): 0 is false, anything else is true."""

    __slots__ = ("raw",)

    raw: int

    def __init__(self, value: "int | bool | RwBool" = 0) -> None:
        object.__setattr__(self, "raw", int(value) & 0xFFFFFFFF)

    @override
    def __setattr__(self, name: str, value: object) -> None:
        raise AttributeError("RwBool is immutable")

    @override
    def __delattr__(self, name: str) -> None:
        raise AttributeError("RwBool is immutable")

    @override
    def __reduce__(self) -> tuple[type["RwBool"], tuple[int]]:
        return type(self), (self.raw,)

    def __bool__(self) -> bool:
        return self.raw != 0

    def __index__(self) -> int:
        return self.raw

    @property
    def signed(self) -> int:
        return self.raw - 0x100000000 if self.raw & 0x80000000 else self.raw

    @override
    def __eq__(self, other: object) -> bool:
        if isinstance(other, (bool, RwBool)):
            return bool(self) == bool(other)
        if isinstance(other, int) and other in (0, 1):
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

    @classmethod
    def from_json(cls, value: bool | int) -> "RwBool":
        return cls(value)

    @classmethod
    def read(cls, data: bytes, offset: int = 0, big_endian: bool = False) -> "RwBool":
        return cls(struct.unpack_from(">I" if big_endian else "<I", data, offset)[0])

    def write(self, big_endian: bool = False) -> bytes:
        return struct.pack(">I" if big_endian else "<I", self.raw)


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
        b = i.to_bytes(4, "little", signed=True)
        return RWColor32(b[0] & 0xFF, b[1] & 0xFF, b[2] & 0xFF, b[3] & 0xFF)

    def to_int(self) -> int:
        b = bytes((self.r & 0xFF, self.g & 0xFF, self.b & 0xFF, self.a & 0xFF))
        return int.from_bytes(b, "little", signed=True)


@dataclass
class RW_UV:
    u: float = 0.0
    v: float = 0.0
