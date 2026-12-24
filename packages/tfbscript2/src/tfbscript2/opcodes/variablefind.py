from typing import override

from .. import globals as gs
from ..constants import COL_KEYWORD, BlockKind
from ..file_structs import FileScriptRef
from ..referencereader import ParamDesc
from ..scriptreference import ScriptReference
from ..util import Ref, require
from ..valuetypes.intmeasurement import IntMeasurement
from ..valuetypes.scriptactor import TFBType_ScriptActor
from .opcode import OpBlock, OpCode


class VariableFind(OpBlock):
    variable: FileScriptRef
    owner: FileScriptRef
    valueType: IntMeasurement | ScriptReference
    kind: int = -1
    # --- end values

    def __init__(self, flags: int = 0):
        super().__init__(flags)

    @override
    def GetName(self) -> str | None:
        return "find variable"

    @override
    def BlockType(self) -> int:
        return BlockKind.BLOCK_FIND

    @override
    def Parse(self) -> int:
        ParamDesc.Text(require(self.GetName()), COL_KEYWORD, None)

        ParamDesc.Text("", 0xFFFFFF, None)
        ParamDesc.Reference(Ref(self, "variable"), None)

        ParamDesc.Text("owned by", 0xFFFFFF, None)

        ParamDesc.Reference(Ref(self, key="owner"), TFBType_ScriptActor())

        return 0x18

    @override
    def Execute(self) -> int:
        # Not implemented because library doesnt implement runtime
        return super().Execute()

    @override
    def Clone(self) -> OpCode | None:
        op = VariableFind(
            flags=self.flags,
        )
        gs.TFB_SCRIPT_ARENA.append(op)
        return op

    # --- end override


TFBType_VariableFind = VariableFind()
