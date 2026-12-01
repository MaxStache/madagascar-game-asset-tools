from typing import override

from .util import unwrap

from .constants import COL_KEYWORD, W_LABEL, FLG_IsEditor

from .referencereader import ParamDesc

from . import globals as gs
from .opcode import OpCode

class VariableCreate(OpCode):
    # --- end values

    def __init__(self, flags: int = 0):
        super().__init__(flags)

    @override
    def GetName(self) -> str | None:
        return "create variable"

    @override
    def Parse(self) -> int:
        keyword = ParamDesc(unwrap(self.GetName()), COL_KEYWORD, W_LABEL)
        if FLG_IsEditor:
            gs.TFB_PARAM_DESCS.append(keyword)

        refReader = ParamDesc()
        refReader.ReadRef()

        return 0

    # TODO: REMOVE, NOT USED IN VAR CREATE 
    @override
    def Clone(self) -> OpCode | None:
        print("!!!!! CLONED VAR CREATE")
        op = VariableCreate(
            flags=self.flags,
        )
        gs.TFB_SCRIPT_ARENA.append(op)
        return op
    
    # --- end override

TFBType_VariableCreate = VariableCreate()