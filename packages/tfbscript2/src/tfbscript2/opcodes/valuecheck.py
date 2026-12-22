import copy
from typing import override

from ..constants import COL_KEYWORD

from ..util import Ref, require

from ..valuetypes.valueinterface import TFBType_ValueInterface

from ..file_structs import FileScriptRef, FileScriptValue

# from .constants import COL_KEYWORD, W_LABEL, FLG_IsEditor

from ..referencereader import ParamDesc, RelOpParam, ValueParam

from .. import globals as gs
from .opcode import OpCode, OpBlock


class ValueCheck(OpBlock):
    lhs: FileScriptRef | None = None
    relOp: int | None = None
    rhs: FileScriptValue
    # --- end values

    def __init__(
        self,
        flags: int = 0,
        lhs: FileScriptRef | None = None,
        relOp: int | None = None,
        rhs: FileScriptValue | None = None,
    ):
        super().__init__(flags)
        self.lhs = lhs
        self.relOp = relOp
        self.rhs = rhs if rhs is not None else FileScriptValue()

    @override
    def GetName(self) -> str | None:
        return "check value"

    @override
    def Parse(self) -> int:
        ParamDesc.Text(require(self.GetName()), COL_KEYWORD, None)

        ParamDesc.Reference(Ref(self, "lhs"), TFBType_ValueInterface())

        RelOpParam.RelOpParam(Ref(self, "relOp"))

        ValueParam.ValueParam(Ref(self, "rhs"), require(gs.TFB_PARSED_REF_TYPE), "", 4)

        return 0x18

    @override
    def Clone(self) -> OpCode | None:
        op = ValueCheck(flags=self.flags, lhs=self.lhs, relOp=self.relOp, rhs=copy.deepcopy(self.rhs))
        gs.TFB_SCRIPT_ARENA.append(op)
        return op

    # --- end override


TFBType_ValueCheck = ValueCheck()
