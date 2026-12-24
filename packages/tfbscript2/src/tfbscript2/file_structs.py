from dataclasses import dataclass, field
from enum import IntEnum
from typing import NamedTuple


@dataclass
class FileScriptRef:
    sub: int = 0  # bits 5-0
    scope: int = 0  # bits 7-6
    member: int = 0  # bits 13-8
    index: int = 0  # bits 31-14

    @classmethod
    def from_word(cls, word: int) -> "FileScriptRef":
        return cls(
            sub=word & 0x3F,
            scope=(word >> 6) & 0x3,
            member=(word >> 8) & 0x3F,
            index=(word >> 14) & 0x3FFFF,
        )

    def to_word(self) -> int:
        return (
            (self.index & 0x3FFFF) << 14
            | (self.member & 0x3F) << 8
            | (self.scope & 0x3) << 6
            | (self.sub & 0x3F)
        )


class FileScriptValueTag(IntEnum):
    VALUE_INT = 0x0
    VALUE_RANDOM_INT = 0x1
    VALUE_REFERENCE = 0x2
    VALUE_FLOAT = 0x10
    VALUE_RANDOM_FLOAT = 0x11
    VALUE_COLOR = 0x20
    VALUE_POINT = 0x30
    VALUE_FLOAT_ALT = 0x80


class RGBA(NamedTuple):
    r: int
    g: int
    b: int
    a: int

class XY(NamedTuple):
    x: float
    y: float

@dataclass
class FileScriptValueTerm:
    # colour: [r, g, b, a] (u8), point: [x, y] (u16): lists so ParamDesc can write through them
    value: FileScriptRef | int | float | list[int] = 0

@dataclass
class FileScriptValue:
    termA: FileScriptValueTerm = field(default_factory=FileScriptValueTerm)
    termB: FileScriptValueTerm = field(default_factory=FileScriptValueTerm)
    relop: int = field(default=0)
    tagA: FileScriptValueTag = field(default=FileScriptValueTag.VALUE_INT)
    tagB: FileScriptValueTag = field(default=FileScriptValueTag.VALUE_INT)
    op: int = field(default=0)
