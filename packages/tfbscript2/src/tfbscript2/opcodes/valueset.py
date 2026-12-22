import copy
from typing import override

from ..valuetypes.valueinterface import TFBType_ValueInterface

from ..constants import COL_KEYWORD

from ..util import Ref, require

from ..file_structs import FileScriptRef, FileScriptValue

from ..referencereader import ParamDesc, ValueParam

from .. import globals as gs
from .opcode import OpCode


class ValueSet(OpCode):
    target: FileScriptRef | None = None
    value: FileScriptValue | None = None
    # --- end values

    def __init__(
        self,
        flags: int = 0,
        target: FileScriptRef | None = None,
        value: FileScriptValue | None = None,
    ):
        super().__init__(flags)
        self.target = target
        self.value = value if value is not None else FileScriptValue()

    @override
    def GetName(self) -> str | None:
        return "set value"

    @override
    def Parse(self) -> int:
        ParamDesc.Text(require(self.GetName()), COL_KEYWORD, None)

        ParamDesc.Reference(Ref(self, "target"), TFBType_ValueInterface())

        ParamDesc.Text("=", 0xFFFFFF)

        ValueParam.ValueParam(
            Ref(self, "value"), require(gs.TFB_PARSED_REF_TYPE), "", 4
        )

        return 0x18

    @override
    def Execute(self) -> int:
        # Not implemented because library doesnt implement runtime
        return super().Execute()

    @override
    def Clone(self) -> OpCode | None:
        op = ValueSet(
            flags=self.flags,
            target=self.target,
            value=copy.deepcopy(self.value),
        )
        gs.TFB_SCRIPT_ARENA.append(op)
        return op

    # --- end override


TFBType_ValueSet = ValueSet()
