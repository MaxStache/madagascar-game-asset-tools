from typing import override

from ..util import require

from ..constants import COL_KEYWORD, W_LABEL, FLG_IsEditor

from ..referencereader import ParamDesc

from .. import globals as gs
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
        keyword = ParamDesc(require(self.GetName()), COL_KEYWORD, W_LABEL)
        if FLG_IsEditor:
            gs.TFB_PARAM_DESCS.append(keyword)

        refReader = ParamDesc()
        refReader.ReadRef()

        return 0

    @override
    def Clone(self) -> OpCode | None:
        if gs.EXTENDED_OP_CLONING:
            op = VariableCreate(
                flags=self.flags,
            )
            gs.TFB_SCRIPT_ARENA.append(op)
            return op
        else:
            super().Clone()
    
    # --- end override

TFBType_VariableCreate = VariableCreate()