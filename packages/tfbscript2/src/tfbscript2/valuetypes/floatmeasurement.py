from typing import override

from ..scriptreference import ScriptReference
from .intmeasurement import IntMeasurement


class FloatMeasurement(IntMeasurement):
    @override
    def GetValueType(self) -> int:
        return 0x10

    @override
    def GetInt(self, owner: ScriptReference) -> int:
        return int(self.GetFloat(owner))

    @override
    def GetFloat(self, owner: ScriptReference) -> float:
        return 0

    @override
    def SetInt(self, value: int, owner: ScriptReference):
        return self.SetFloat(value, owner)

    @override
    def SetFloat(self, value: float, owner: ScriptReference):
        return
    
    # --- end override

TFBType_FloatMeasurement = FloatMeasurement()
