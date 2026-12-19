from typing import override

from ..file_structs import FileScriptRef

#from .constants import COL_KEYWORD, W_LABEL, FLG_IsEditor

from ..referencereader import ParamDesc

from .. import globals as gs
from .opcode import OpCode

class ValueCheck(OpCode):
    lhs: FileScriptRef | None
    # --- end values

    def __init__(self, flags: int = 0, lhs: FileScriptRef | None = None):
        super().__init__(flags)
        self.lhs = lhs

    @override
    def GetName(self) -> str | None:
        return "check value"

    @override
    def Parse(self) -> int:
        refReader = ParamDesc()
        self.lhs = refReader.ReadRef()

        # TODO: IMP

        return 0

    @override
    def Clone(self) -> OpCode | None:
        op = ValueCheck(
            flags=self.flags,
            lhs=self.lhs,
        )
        gs.TFB_SCRIPT_ARENA.append(op)
        return op
    
    # --- end override

TFBType_ValueCheck = ValueCheck()