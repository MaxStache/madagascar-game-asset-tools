from dataclasses import dataclass

from .util import unwrap
from .nametable import NameEntry, TFBFindGlobalSymbol, TFBGetSymbol
from .constants import FLG_IsEditor, LOCAL_BASE
from . import globals as gs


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


class ParamDesc:
    def __init__(
        self,
        label: str = "",
        col: int = 0,
        k: int = 0,
        ch: list[str] | None = None,
        tgt: str | None = None,
    ):
        if FLG_IsEditor:
            self.text = label
        else:
            self.text = ""  # +0x000 char[256]
        self.index = -1  # +0x100
        self.unk104 = None
        self.colour = col  # +0x108, editor leftover
        self.kind = k  # +0x10C  1 = set, 0 = user
        self.valueType = None  # +0x110
        self.unk114 = None
        self.target = tgt

    def ReadRef(self) -> FileScriptRef:
        ref = gs.gTfbParser.readUint32()
        if ref == 0xFFFFFF:
            return FileScriptRef.from_word(ref)

        ref = FileScriptRef.from_word(ref)

        idx = ref.index

        # GLOBALS
        if idx < LOCAL_BASE:
            raise NotImplementedError("GLOBALS IN READREF NOT FULLY IMPLEMENTED YET")
            isFindVariableTarget = False
            src: NameEntry = gs.TFB_SCOPES[0].table[idx]

            # if unwrap(gs.TFB_PARSING_OP).BlockType() == 6:
            #    isFindVariableTarget = (
            #        unwrap(cast(VariableFind, gs.TFB_PARSING_OP)).kind == -1
            #    )

            globalSymSlot = TFBFindGlobalSymbol(src.nameHash)
            if isFindVariableTarget or globalSymSlot < 0:
                pass
            else:
                if TFBGetSymbol(globalSymSlot) == None:
                    src.refCount += 1

            # Replace symbol idx in ref with slot
            ref.index = globalSymSlot

        if gs.TFB_PARSED_REF_TYPE is None:
            gs.TFB_PARSED_REF_TYPE = unwrap(gs.TFB_CURRENT_SCRIPT).TFBGetRefType(
                ref, -1
            )

        return ref
