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
        from .behaviorset import TFBType_BehaviorSet
        from .memorycheck import TFBType_MemoryCheck
        from .objectreference import TFBType_ObjectReference
        from .objectremove import TFBType_ObjectRemove
        from .opbehavior import TFBType_Behavior, TFBType_NewBehavior
        from .opcomment import TFBType_OpComment
        from .opdebugprint import TFBType_OpDebugPrint
        from .opifelse import TFBType_OpIfElse
        from .variablecreate import TFBType_VariableCreate
        from .variablefind import TFBType_VariableFind
        from .objectcontrol import TFBType_ObjectControl
        from .objectspawn import TFBType_ObjectSpawn
        from .objectdisplace import TFBType_ObjectDisplace    

        TFBType_NewBehavior.ResolveOrDeclareSymbol(
            TFBType_OpCode(), "new behavior", None
        )
        TFBType_VariableCreate.ResolveOrDeclareSymbol(TFBType_OpCode(), None, None)
        TFBType_VariableFind.ResolveOrDeclareSymbol(TFBType_OpCode(), None, None)
        TFBType_MemoryCheck.ResolveOrDeclareSymbol(TFBType_OpCode(), None, None)
        TFBType_ObjectControl.ResolveOrDeclareSymbol(TFBType_OpCode(), None, None)
        TFBType_ObjectReference.ResolveOrDeclareSymbol(TFBType_OpCode(), None, None)
        TFBType_BehaviorSet.ResolveOrDeclareSymbol(TFBType_OpCode(), None, None)
        TFBType_ObjectSpawn.ResolveOrDeclareSymbol(TFBType_OpCode(), None, None)
        TFBType_ObjectRemove.ResolveOrDeclareSymbol(TFBType_OpCode(), None, None)
        # TODO: ObjectReset reset
        TFBType_ObjectDisplace.ResolveOrDeclareSymbol(TFBType_OpCode(), None, None)
        TFBType_Behavior.ResetStatics()
        TFBType_OpComment.ResolveOrDeclareSymbol(TFBType_OpCode(), None, None)
        TFBType_OpDebugPrint.ResolveOrDeclareSymbol(TFBType_OpCode(), None, None)
        TFBType_OpIfElse.ResolveOrDeclareSymbol(TFBType_OpCode(), None, None)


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
