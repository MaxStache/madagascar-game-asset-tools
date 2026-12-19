from typing import override

from ..scriptreference import ScriptReference
from .valueinterface import TFBType_ValueInterface, ValueInterface


class Measurement(ValueInterface):
    @override
    def GetType(self) -> ScriptReference | None:
        return TFBType_Measurement

    @override
    def GetBaseType(self) -> ScriptReference | None:
        return TFBType_ValueInterface()

    # --- end override

    def GetInt(self, owner: ScriptReference) -> int:
        return 0

    def GetFloat(self, owner: ScriptReference) -> float:
        return float(self.GetInt(owner))

    def SetInt(self, value: int, owner: ScriptReference):
        return

    def SetFloat(self, value: float, owner: ScriptReference):
        self.SetInt(int(value), owner)

    # --- end virtual


TFBType_Measurement = Measurement()
