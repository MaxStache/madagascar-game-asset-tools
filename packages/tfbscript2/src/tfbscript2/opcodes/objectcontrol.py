from typing import override

from ..valuetypes.scriptactor import TFBType_ScriptActor

from .. import globals as gs
from ..constants import COL_KEYWORD, BlockKind
from ..file_structs import FileScriptRef
from ..referencereader import ParamDesc, ScriptModeParam
from ..util import Ref, require
from .opcode import OpBlock, OpCode


class ObjectControl(OpBlock):
    target: FileScriptRef | None = None
    mode: int = 0
    # --- end values

    def __init__(
        self,
        flags: int = 0,
        target: FileScriptRef | None = None,
        mode: int = 0,
    ):
        super().__init__(flags)
        self.target = target
        self.mode = mode

    @override
    def GetName(self) -> str | None:
        return "control"

    @override
    def BlockType(self) -> int:
        return BlockKind.BLOCK_SELF

    @override
    def Parse(self) -> int:
        ParamDesc.Text(require(self.GetName()), COL_KEYWORD, None)

        ParamDesc.Reference(Ref(self, "target"), None)

        if require(gs.TFB_PARSED_REF_TYPE).GetType() == TFBType_ScriptActor():
            ScriptModeParam.ScriptModeParam(Ref(self, "mode"))
        else:
            self.mode = 0

        return 0x10

    @override
    def Clone(self) -> OpCode | None:
        op = ObjectControl(
            flags=self.flags,
            target=self.target,
            mode=self.mode,
        )
        gs.TFB_SCRIPT_ARENA.append(op)
        return op

    # --- end override


TFBType_ObjectControl = ObjectControl()
