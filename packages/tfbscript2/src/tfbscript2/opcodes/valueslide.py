import copy
from typing import override

from ..valuetypes.referenceset import ReferenceSet
from ..file_structs import FileScriptRef, FileScriptValue
from ..util import Ref, require
from ..constants import COL_KEYWORD
from ..referencereader import ParamDesc, ValueParam
from .. import globals as gs
from .opcode import OpCode, OpBlock


class ValueSlide(OpBlock):
    variable: FileScriptRef | None = None
    target: FileScriptValue | None = None
    duration: FileScriptValue | None = None
    easeIn: int = 0
    easeOut: int = 0
    active: ReferenceSet | None = None
    # --- end values

    def __init__(
        self,
        flags: int = 0,
        variable: FileScriptRef | None = None,
        target: FileScriptValue | None = None,
        duration: FileScriptValue | None = None,
        easeIn: int = 0,
        easeOut: int = 0,
        active: ReferenceSet | None = None,
    ):
        super().__init__(flags)
        self.variable = variable
        self.target = target if target is not None else FileScriptValue()
        self.duration = duration if duration is not None else FileScriptValue()
        self.easeIn = easeIn
        self.easeOut = easeOut
        self.active = active if active is not None else ReferenceSet()

    @override
    def GetName(self) -> str | None:
        return "slide value"

    @override
    def Parse(self) -> int:
        ParamDesc.Text(require(self.GetName()), COL_KEYWORD, None)

        ParamDesc.Reference(Ref(self, "variable"), None)

        ParamDesc.Text("to", 0xFFFFFF)
        ValueParam.ValueParam(
            Ref(self, "target"), require(gs.TFB_PARSED_REF_TYPE), "", 4
        )
        ParamDesc.Text("over", 0xFFFFFF)

        require(self.target).relop = 1
        ValueParam.ValueParam(Ref(self, "duration"), None, "seconds", 4)

        ParamDesc.Text("EASE:", 0xFFFFFF)
        ParamDesc.NumberInt32(Ref(self, "easeOut"), None, 0x616161)
        ParamDesc.Text("out", 0xFFFFFF)
        ParamDesc.NumberInt32(Ref(self, "easeIn"), None, 0x616161)
        ParamDesc.Text("in", 0xFFFFFF)

        return 0x44

    @override
    def Clone(self) -> OpCode | None:
        op = ValueSlide(
            flags=self.flags,
            variable=self.variable,
            target=copy.deepcopy(self.target),
            duration=copy.deepcopy(self.duration),
            easeIn=self.easeIn,
            easeOut=self.easeOut,
            active=copy.copy(self.active),
        )
        gs.TFB_SCRIPT_ARENA.append(op)
        return op

    # --- end override


TFBType_ValueSlide = ValueSlide()
