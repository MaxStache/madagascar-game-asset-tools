from typing import override

from ..file_structs import FileScriptRef

from ..util import Ref, require

from ..constants import COL_KEYWORD

from ..referencereader import ParamDesc

from .. import globals as gs
from .opcode import OpCode


class VariableCreate(OpCode):
    variable: FileScriptRef
    # --- end values

    def __init__(self, flags: int = 0):
        super().__init__(flags)

    @override
    def GetName(self) -> str | None:
        return "create variable"

    @override
    def Parse(self) -> int:
        ParamDesc.Text(require(self.GetName()), COL_KEYWORD, None)

        ParamDesc.Reference(Ref(self, "variable"), None)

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
