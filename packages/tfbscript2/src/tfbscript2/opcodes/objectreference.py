from typing import override

from ..constants import COL_KEYWORD

from ..util import Ref, require

from ..file_structs import FileScriptRef

from ..referencereader import ParamDesc

from .. import globals as gs
from .opcode import OpCode
from ..valuetypes.userreference import TFBType_UserReference


class ObjectReference(OpCode):
    target: FileScriptRef
    value: FileScriptRef
    # --- end values

    def __init__(self, flags: int = 0):
        super().__init__(flags)

    @override
    def GetName(self) -> str | None:
        return "set reference"

    @override
    def Parse(self) -> int:
        ParamDesc.Text(require(self.GetName()), COL_KEYWORD, None)

        ParamDesc.Reference(Ref(self, "target"), TFBType_UserReference)

        ParamDesc.Text("to", 0xFFFFFF)

        ParamDesc.Reference(Ref(self, "value"), TFBType_UserReference)

        return 0x10

    @override
    def Execute(self) -> int:
        # Not implemented because library doesnt implement runtime
        return super().Execute()

    @override
    def Clone(self) -> OpCode | None:
        op = ObjectReference(
            flags=self.flags,
        )
        gs.TFB_SCRIPT_ARENA.append(op)
        return op

    # --- end override


TFBType_ObjectReference = ObjectReference()
