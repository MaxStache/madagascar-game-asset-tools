from __future__ import annotations

import zlib
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from .constants import LOCAL_BASE

from .util import require

from . import globals as gs

if TYPE_CHECKING:
    from .scriptreference import ScriptReference


@dataclass
class NameEntry:
    name: str = field(default="")
    value: int = field(default=0x0)
    nameHash: int = field(default=0x0)
    refCount: int = field(default=0)


def NameHashNoCase(name: str | None) -> int:
    if name is None:
        return 0

    raw = bytes(c + 0x20 if 0x41 <= c <= 0x5A else c for c in name.encode("latin-1"))
    return zlib.crc32(raw) ^ 0xFFFFFFFF


def BuildTypedName(
    _type: ScriptReference, name: str | None, valueType: ScriptReference | None
) -> str:
    from .opcodes.opcode import TFBType_OpCode
    from .opcodes.opbehavior import TFBType_Behavior
    from .typecheck import TFBIsTypeOf

    suffix = ""
    if valueType != None and (_type.GetType() != valueType.GetType()):
        valueTypeType = valueType.GetType()
        assert valueTypeType

        suffix = f"::{valueTypeType.GetTypeName()}"

    if not name:
        if (
            TFBIsTypeOf(_type, TFBType_OpCode()) == 0
            or _type.GetType() == TFBType_Behavior
        ):
            name = require(_type.GetName())
        else:
            name = require(_type.GetTypeName())

    typeTypeName = require(_type.GetType()).GetTypeName()
    return f"{name}::{typeTypeName}{suffix}"


def SplitTypedName(src: str) -> tuple[str, str, str]:
    # skip past the first "::"
    i = src.find("::")
    if i == -1:
        return ("", "", "")

    p = i + 2
    while p < len(src) and src[p] == ":":
        p += 1

    name = src[: p - 2]
    sub_start = p

    # skip past the second "::"
    i = src.find("::", sub_start)
    if i == -1:
        # no second "::": sub and type both get the rest
        sub = src[sub_start:]
        return name, sub, sub

    p = i + 2
    while p < len(src) and src[p] == ":":
        p += 1

    sub = src[sub_start : p - 2]
    declType = src[p:]
    return name, sub, declType


class NameTable(list[NameEntry]):
    def Read(self):
        from . import globals as gs

        count = gs.gTfbParser.readUint32()

        for _ in range(count):
            name = gs.gTfbParser.readPString()

            e = NameEntry()
            e.value = gs.gTfbParser.readUint32()
            e.nameHash = NameHashNoCase(name)
            e.refCount = 0
            e.name = name

            self.append(e)


@dataclass
class SymbolScope:
    table: NameTable = field(default_factory=NameTable)


@dataclass
class SymbolTableEntry:
    obj: ScriptReference | None = None
    flag: int = field(default=0)
    nameHash: int = field(default=0)


def TFBFindGlobalSymbol(nameHash: int) -> int:
    for i, e in enumerate(gs.TFB_GLOBAL_SYMBOLS):
        if e.nameHash == nameHash:
            return i
    return -1

def TFBGetSymbol(slot: int, wantObject: bool = False) -> ScriptReference | None:
    if slot < LOCAL_BASE:
        s = gs.TFB_GLOBAL_SYMBOLS[slot]

        # flag = 1: declared but not bound yet
        return None if (s.flag == 1 and wantObject) else s.obj
        
    return require(gs.TFB_CURRENT_SCRIPT).locals[slot - LOCAL_BASE];

def DbgSymbolName(slot: int) -> str:
    from .constants import RefContstants

    # Special refs: self, controller, each, ...
    if slot >= RefContstants.REF_FOUND:
        return "^" + RefContstants(slot).name.removeprefix("REF_").lower()

    # Locals: one entry in locals per entry in the script's local scope table
    if slot >= LOCAL_BASE:
        i = slot - LOCAL_BASE
        table = gs.TFB_SCOPES[1].table
        return table[i].name if i < len(table) else f"<local #{i}>"

    # Globals: match the symbol's name hash against the file's global name table
    if slot >= len(gs.TFB_GLOBAL_SYMBOLS):
        return f"<global #{slot}>"
    s = gs.TFB_GLOBAL_SYMBOLS[slot]
    for e in gs.TFB_SCOPES[0].table:
        if e.nameHash == s.nameHash:
            return e.name

    # Built-in symbol (opcode, type, ...) that the script never named
    return (s.obj.GetName() if s.obj is not None else None) or f"<global #{slot} {s.nameHash:08X}>"
