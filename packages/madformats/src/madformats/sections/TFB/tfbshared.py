"""Shared TFB (Toys for Bob) stream structures.

Layouts reverse-engineered from the PC Game.exe stream readers:

- TFBCurve          FUN_0045af70 (v1: FUN_0045ada0, v2: FUN_0045ae00)
- TFBKeyList        FUN_0045ac70 (v1: FUN_0045a5d0, v2: FUN_0045a6e0)
- TFBKeyValue       FUN_004600d0
- TFBTexSet         FUN_0045abb0 (v1: FUN_0045a4b0)
- tfb string        FUN_00460020 (u32 length + bytes, no terminator)

Every structure keeps unknown words verbatim so a read/write round trip is
byte-identical.
"""

from dataclasses import dataclass, field
from typing import BinaryIO

from madformats.lib.parser import Parser
from madformats.lib.writer import write_f32, write_u8, write_u32

TFB_V1 = 0x0F0F0001
TFB_V2 = 0x0F0F0002
TFB_V3 = 0x0F0F0003
TFB_V4 = 0x0F0F0004
TFB_V5 = 0x0F0F0005


def read_tfb_string(parser: Parser) -> bytes:
    length = parser.readInt32()
    if length > 0:
        return parser.readBytes(length)
    return b""


def write_tfb_string(f: BinaryIO, value: bytes) -> None:
    write_u32(f, len(value))
    f.write(value)


@dataclass
class TFBKeyValue:
    """A typed key value. 0/1: u8 (bool), 2: u32, 3: f32, 4: 4 x f32 (RGBA)."""

    valueType: int = 3
    value: int | float | tuple[float, float, float, float] | None = 0.0

    @classmethod
    def read(cls, parser: Parser) -> "TFBKeyValue":
        kv = cls(valueType=parser.readUint32(), value=None)
        if kv.valueType in (0, 1):
            kv.value = parser.readUint8()
        elif kv.valueType == 2:
            kv.value = parser.readUint32()
        elif kv.valueType == 3:
            kv.value = parser.readFloat()
        elif kv.valueType == 4:
            kv.value = tuple(parser.readFloat() for _ in range(4))  # type: ignore[assignment]
        return kv

    def write(self, f: BinaryIO) -> None:
        write_u32(f, self.valueType)
        if self.valueType in (0, 1):
            write_u8(f, int(self.value))  # type: ignore[arg-type]
        elif self.valueType == 2:
            write_u32(f, int(self.value))  # type: ignore[arg-type]
        elif self.valueType == 3:
            write_f32(f, float(self.value))  # type: ignore[arg-type]
        elif self.valueType == 4:
            for v in self.value:  # type: ignore[union-attr]
                write_f32(f, v)


@dataclass
class TFBKey:
    time: float = 0.0
    value: TFBKeyValue = field(default_factory=TFBKeyValue)


@dataclass
class TFBKeyList:
    version: int = TFB_V2
    unknown08: int = 0
    name: bytes = b""
    unknown0C: int = 0
    unknown10: int = 4
    keys: list[TFBKey] = field(default_factory=list)
    unknown18: float = 1.0  # v2 only

    @classmethod
    def read(cls, parser: Parser) -> "TFBKeyList":
        kl = cls(version=parser.readUint32())
        if kl.version not in (TFB_V1, TFB_V2):
            return kl
        kl.unknown08 = parser.readUint32()
        kl.name = read_tfb_string(parser)
        kl.unknown0C = parser.readUint32()
        kl.unknown10 = parser.readUint32()
        count = parser.readInt32()
        for _ in range(max(count, 0)):
            t = parser.readFloat()
            kl.keys.append(TFBKey(time=t, value=TFBKeyValue.read(parser)))
        if kl.version == TFB_V2:
            kl.unknown18 = parser.readFloat()
        return kl

    def write(self, f: BinaryIO) -> None:
        write_u32(f, self.version)
        if self.version not in (TFB_V1, TFB_V2):
            return
        write_u32(f, self.unknown08)
        write_tfb_string(f, self.name)
        write_u32(f, self.unknown0C)
        write_u32(f, self.unknown10)
        write_u32(f, len(self.keys))
        for key in self.keys:
            write_f32(f, key.time)
            key.value.write(f)
        if self.version == TFB_V2:
            write_f32(f, self.unknown18)


@dataclass
class TFBCurve:
    """Animated value curve (used for material colour / alpha)."""

    version: int = TFB_V2
    unknown0C: int = 0
    unknown08: int = 0
    duration: float = 1.0  # +0x10, divisor of +0x14
    startTime: float = 0.0  # +0x14, v2 only
    keyList: TFBKeyList = field(default_factory=TFBKeyList)

    @classmethod
    def read(cls, parser: Parser) -> "TFBCurve":
        c = cls(version=parser.readUint32())
        if c.version not in (TFB_V1, TFB_V2):
            return c
        c.unknown0C = parser.readUint32()
        c.unknown08 = parser.readUint32()
        c.duration = parser.readFloat()
        if c.version == TFB_V2:
            c.startTime = parser.readFloat()
        c.keyList = TFBKeyList.read(parser)
        return c

    def write(self, f: BinaryIO) -> None:
        write_u32(f, self.version)
        if self.version not in (TFB_V1, TFB_V2):
            return
        write_u32(f, self.unknown0C)
        write_u32(f, self.unknown08)
        write_f32(f, self.duration)
        if self.version == TFB_V2:
            write_f32(f, self.startTime)
        self.keyList.write(f)


@dataclass
class TFBTexSet:
    """Texture set (flipbook). v1: f32 rate, u32 type, u32 count, count x rwID_TEXTURE."""

    version: int = TFB_V1
    rate: float = 0.0
    setType: int = 0
    textures: list = field(default_factory=list)  # list[RW_Texture]

    @classmethod
    def read(cls, parser: Parser) -> "TFBTexSet":
        from madformats.sections.TEXTURE_0006 import RW_Texture

        ts = cls(version=parser.readUint32())
        if ts.version != TFB_V1:
            return ts
        ts.rate = parser.readFloat()
        ts.setType = parser.readUint32()
        count = parser.readInt32()
        for _ in range(max(count, 0)):
            ts.textures.append(RW_Texture.read(parser))
        return ts

    def write(self, f: BinaryIO, stamp: int) -> None:
        write_u32(f, self.version)
        if self.version != TFB_V1:
            return
        write_f32(f, self.rate)
        write_u32(f, self.setType)
        write_u32(f, len(self.textures))
        for tex in self.textures:
            tex.write(f, stamp)
