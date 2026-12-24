from typing import override

from .. import globals as gs
from ..constants import BlockKind
from .opcode import OpBlock, OpCode


class OpIfElse(OpBlock):
    # --- end values

    def __init__(
        self,
        flags: int = 0,
    ):
        super().__init__(flags)

    @override
    def GetName(self) -> str | None:
        return "if/else"

    @override
    def BlockType(self) -> int:
        return BlockKind.BLOCK_IFELSE

    @override
    def Parse(self) -> int:
        return 0x08

    @override
    def Clone(self) -> OpCode | None:
        op = OpIfElse(flags=self.flags)
        gs.TFB_SCRIPT_ARENA.append(op)
        return op

    # --- end override


TFBType_OpIfElse = OpIfElse()
