from typing import override

from .. import globals as gs
from ..opcode import OpCode, TFBType_OpCode


class OpComment(OpCode):
    text: str = ""
    # --- end values

    def __init__(self, flags: int = 0):
        super().__init__(flags)
        self.text = ""

    @override
    def GetName(self) -> str | None:
        return "comment:"

    @override
    def Parse(self) -> int:
        if TFBType_OpCode != None:
            self.text = gs.gTfbParser.readPString()

            if gs.WRITE_VERBOSE_LOG:
                print(
                    f"\t\t-> {self.text.replace("\n", "\n\t\t  ")}"
                )
        return 0

    @override
    def Clone(self) -> OpCode | None:
        if gs.EXTENDED_OP_CLONING:
            op = OpComment(
                flags=self.flags,
            )
            gs.TFB_SCRIPT_ARENA.append(op)
            return op
        else:
            super().Clone()

    # --- end override


TFBType_OpComment = OpComment()
