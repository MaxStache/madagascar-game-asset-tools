from typing import override

from .. import globals as gs
from ..constants import COL_KEYWORD
from ..file_structs import FileScriptRef
from ..opcodes.opbehavior import TFBType_Behavior
from ..referencereader import ParamDesc
from ..util import Ref, require
from .opcode import OpCode


class BehaviorSet(OpCode):
    behavior: FileScriptRef | None
    # --- end values

    def __init__(
        self,
        flags: int = 0,
        behavior: FileScriptRef | None = None,
    ):
        super().__init__(flags)
        self.behavior = behavior

    @override
    def GetName(self) -> str | None:
        return "set behavior"

    @override
    def Parse(self) -> int:
        ParamDesc.Text(require(self.GetName()), COL_KEYWORD, None)

        ParamDesc.Reference(Ref(self, "behavior"), TFBType_Behavior)

        return 0xC

    @override
    def Clone(self) -> OpCode | None:
        op = BehaviorSet(flags=self.flags, behavior=self.behavior)
        gs.TFB_SCRIPT_ARENA.append(op)
        return op

    # --- end override


TFBType_BehaviorSet = BehaviorSet()
