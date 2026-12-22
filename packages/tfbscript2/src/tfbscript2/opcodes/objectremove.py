from typing import override

from ..valuetypes.placement import TFBType_Placement
from ..constants import COL_KEYWORD
from ..util import Ref, require
from ..file_structs import FileScriptRef
from ..referencereader import ParamDesc

from .. import globals as gs
from .opcode import OpCode


class ObjectRemove(OpCode):
    target: FileScriptRef | None
    # --- end values

    def __init__(self, flags: int = 0, target: FileScriptRef | None = None):
        super().__init__(flags)
        self.target = target

    @override
    def GetName(self) -> str | None:
        return "remove"

    @override
    def Parse(self) -> int:
        ParamDesc.Text(require(self.GetName()), COL_KEYWORD, None)

        ParamDesc.Reference(Ref(self, "target"), TFBType_Placement)

        return 0xC

    @override
    def Execute(self) -> int:
        # Not implemented because library doesnt implement runtime
        return super().Execute()

    @override
    def Clone(self) -> OpCode | None:
        op = ObjectRemove(
            flags=self.flags,
            target=self.target
        )
        gs.TFB_SCRIPT_ARENA.append(op)
        return op

    # --- end override


TFBType_ObjectRemove= ObjectRemove()
