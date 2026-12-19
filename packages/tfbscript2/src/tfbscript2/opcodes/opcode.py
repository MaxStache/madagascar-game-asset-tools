from typing import override

from ..scriptreference import ScriptReference


class OpCode(ScriptReference):
    flags: int

    def __init__(self, flags: int = 0):
        self.flags = flags
        self.SetFlowControl(1)

    @override
    def GetName(self) -> str | None:
        return "op-code"

    @override
    def GetType(self) -> "ScriptReference | None":
        return TFBType_OpCode()

    @override
    def GetKind(self) -> int:
        return 1

    # --- end override

    def BlockType(self) -> int:
        return 0

    def Clone(self) -> "OpCode | None":
        return None

    def Execute(self) -> int:
        raise NotImplementedError(
            "This library does not implement the TFBScript runtime"
        )

    def Parse(self) -> int:
        return 0

    # --- end virtual

    def SetFlowControl(self, flowControl: int):
        self.flags = (self.flags & ~0x07) | (flowControl & 0x07)


class OpRegistrar:
    def RegisterOps(self):
        from .opbehavior import TFBType_NewBehavior, TFBType_Behavior
        from .opcomment import TFBType_OpComment
        from .variablecreate import TFBType_VariableCreate

        TFBType_NewBehavior.ResolveOrDeclareSymbol(
            TFBType_OpCode(), "new behavior", None
        )
        TFBType_VariableCreate.ResolveOrDeclareSymbol(TFBType_OpCode(), None, None)
        # VariableCreate
        # VariableFind
        # MemoryCheck
        # ObjectControl
        # ObjectReference
        # BehaviorSet
        # ObjectSpawn
        # ObjectRemove
        # ObjectReset
        # ObjectDisplace
        TFBType_Behavior.ResetStatics()
        TFBType_OpComment.ResolveOrDeclareSymbol(
            TFBType_OpCode(),
            None,
            None,  # type: ignore
        )
        # OpDebugPrint
        # OpIfElse


_opcodeProto: OpCode | None = None


def TFBType_OpCode() -> OpCode:
    global _opcodeProto
    if _opcodeProto is None:
        _opcodeProto = OpCode()
        OpRegistrar().RegisterOps()
    return _opcodeProto


class OpBlock(OpCode):
    @override
    def BlockType(self) -> int:
        return 1  # Generic Block
