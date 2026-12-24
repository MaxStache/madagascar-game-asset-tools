from typing import override

from .. import globals as gs
from ..constants import COL_KEYWORD
from ..referencereader import AnimationParam, ParamDesc
from ..util import Ref, require
from .opcode import OpBlock, OpCode


class ActorPlayAnim(OpBlock):
    anim: int
    # --- end values

    def __init__(
        self,
        flags: int = 0,
        anim: int = 0,
    ):
        super().__init__(flags)
        self.anim = anim

    @override
    def GetName(self) -> str | None:
        return "play animation"

    @override
    def Parse(self) -> int:
        ParamDesc.Text(require(self.GetName()), COL_KEYWORD, None)

        AnimationParam.AnimationParam(Ref(self, "anim"), False)

        return 0xC

    @override
    def Clone(self) -> OpCode | None:
        op = ActorPlayAnim(flags=self.flags, anim=self.anim)
        gs.TFB_SCRIPT_ARENA.append(op)
        return op

    # --- end override


TFBType_ActorPlayAnim = ActorPlayAnim()
