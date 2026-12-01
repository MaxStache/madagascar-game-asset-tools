from typing import override

from .scriptreference import ScriptReference

class ValueInterface(ScriptReference):
    @override
    def GetName(self) -> str | None:
        return "value"

    @override
    def GetType(self) -> "ScriptReference | None":
        return TFBType_ValueInterface

    # --- end override

    def GetMax(self) -> int:
        return 0x7fffffff # Max for 32bit int

    def GetValueType(self) -> int:
        return 0

    # --- end virtual


TFBType_ValueInterface = ValueInterface()
