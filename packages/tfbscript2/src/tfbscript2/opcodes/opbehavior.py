from typing import override

from ..util import require

from ..referencereader import ParamDesc

from ..valuetypes.userreference import UserReference
from .. import globals as gs
from ..scriptreference import ScriptReference
from .opcode import OpBlock, TFBType_OpCode, OpCode


class OpBehavior(OpBlock):
    name: str | None
    startPC: int
    # --- end values

    def __init__(self, name: str | None = None, startPC: int = 0, flags: int = 0):
        super().__init__(flags)
        self.name = name
        self.startPC = startPC

    @override
    def GetName(self) -> str | None:
        return self.name

    @override
    def GetTypeName(self) -> str | None:
        return "behavior"

    @override
    def GetType(self) -> ScriptReference | None:
        return TFBType_Behavior

    @override
    def GetBaseType(self) -> ScriptReference | None:
        return TFBType_OpCode()

    @override
    def Clone(self) -> OpCode | None:
        op = OpBehavior(
            name=self.GetName(),
            startPC=self.startPC,
            flags=self.flags,
        )
        gs.TFB_SCRIPT_ARENA.append(op)
        return op

    @override
    def Parse(self) -> int:
        ParamDesc.Text(
            require(self.GetName()), 0x32AA00 if self.GetKind() != 0 else 0xFFFFFF
        )
        return 0x10

    @override
    def ResetStatics(self):
        TFBUser_Behavior.SetReferent(None, None)

    # --- end override


class OpPreScript(OpBehavior):
    @override
    def GetKind(self) -> int:
        return 0

    @override
    def Execute(self) -> int:
        # NOTE: Execute is overriten here too, we do this to preserve the warning
        return super().Execute()

    # --- end override


class OpStartup(OpBehavior):
    @override
    def GetKind(self) -> int:
        return 0

    @override
    def Execute(self) -> int:
        # NOTE: Execute is overriten here too, we do this to preserve the warning
        return super().Execute()

    # --- end override


class OpShutDown(OpBehavior):
    @override
    def GetKind(self) -> int:
        return 0

    @override
    def Execute(self) -> int:
        # NOTE: Execute is overriten here too, we do this to preserve the warning
        return super().Execute()

    # --- end override


TFBType_Behavior = OpBehavior("behavior")
TFBType_NewBehavior = OpBehavior()

TFBUser_Behavior = UserReference("behavior", TFBType_Behavior, TFBType_Behavior, 0)
