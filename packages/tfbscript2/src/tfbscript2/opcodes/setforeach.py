from typing import override

from .. import globals as gs
from ..constants import COL_KEYWORD, BlockKind
from ..file_structs import FileScriptRef
from ..referencereader import ParamDesc, SetDirectionParam
from ..util import Ref, require
from ..valuetypes.referenceset import TFBType_ReferenceSet
from .opcode import OpBlock, OpCode


class SetForEach(OpBlock):
    target: FileScriptRef | None = None
    working: int = 0
    # --- end values

    def __init__(
        self,
        flags: int = 0,
        target: FileScriptRef | None = None,
        working: int = 0,
    ):
        super().__init__(flags)
        self.target = target
        self.working = working

    @override
    def GetName(self) -> str | None:
        return "for each"

    @override
    def BlockType(self) -> int:
        return BlockKind.BLOCK_EACH

    @override
    def Parse(self) -> int:
        ParamDesc.Text(require(self.GetName()), COL_KEYWORD, None)

        ParamDesc.Text("in", 0xFFFFFF)

        ParamDesc.Reference(Ref(self, "target"), TFBType_ReferenceSet())

        ParamDesc.Text("working", 0xFFFFFF)
        SetDirectionParam.SetDirectionParam(Ref(self, "working"))

        ParamDesc.Text("do", 0xFFFFFF)

        return 0x10

    @override
    def Clone(self) -> OpCode | None:
        op = SetForEach(
            flags=self.flags,
            target=self.target,
            working=self.working,
        )
        gs.TFB_SCRIPT_ARENA.append(op)
        return op

    # --- end override


TFBType_SetForEach = SetForEach()
