from typing import override

from ..constants import COL_KEYWORD

from ..util import Ref, require
from ..valuetypes.userreference import TFBType_UserReference

from ..file_structs import FileScriptRef

from ..referencereader import ParamDesc

from .. import globals as gs
from .opcode import OpBlock, OpCode


class MemoryCheck(OpBlock):
    variable: FileScriptRef
    value: FileScriptRef
    # --- end values

    def __init__(self, flags: int = 0):
        super().__init__(flags)

    @override
    def GetName(self) -> str | None:
        return "check reference"

    @override
    def Parse(self) -> int:
        ParamDesc.Text(require(self.GetName()), COL_KEYWORD, None)

        ParamDesc.Reference(Ref(self, "variable"), TFBType_UserReference)

        ParamDesc.Text("is", 0xFFFFFF);

        ParamDesc.Reference(
            Ref(self, "value"), require(gs.TFB_PARSED_REF_TYPE).GetType()
        )

        return 0x10

    @override
    def Execute(self) -> int:
        # Not implemented because library doesnt implement runtime
        return super().Execute()

    @override
    def Clone(self) -> OpCode | None:
        op = MemoryCheck(
            flags=self.flags,
        )
        gs.TFB_SCRIPT_ARENA.append(op)
        return op

    # --- end override


TFBType_MemoryCheck = MemoryCheck()
