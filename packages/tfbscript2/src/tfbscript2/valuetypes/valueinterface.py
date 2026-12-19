from typing import override

from ..scriptreference import ScriptReference


class ValueInterface(ScriptReference):
    @override
    def GetName(self) -> str | None:
        return "value"

    @override
    def GetType(self) -> "ScriptReference | None":
        return TFBType_ValueInterface()

    # --- end override

    def GetMax(self) -> int:
        return 0x7FFFFFFF  # Max for 32bit int

    def GetValueType(self) -> int:
        return 0

    # --- end virtual


class ValueOpRegistrar:
    def RegisterOps(self):
        from ..opcodes.valuecheck import TFBType_ValueCheck

        # ExposeGenericValue
        # ValueInc
        # ValueDec
        # ValueSet
        TFBType_ValueCheck.ResolveOrDeclareSymbol(
            TFBType_ValueInterface(),
            None,
            None,
        )
        # ValueCheck
        # ValueLoop
        # ValueSlide

_valueInterfaceProto: ValueInterface | None = None


def TFBType_ValueInterface() -> ValueInterface:
    global _valueInterfaceProto
    if _valueInterfaceProto is None:
        _valueInterfaceProto = ValueInterface()
        ValueOpRegistrar().RegisterOps()
    return _valueInterfaceProto
