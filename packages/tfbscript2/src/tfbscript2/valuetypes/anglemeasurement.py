from typing import override

from ..scriptreference import ScriptReference
from .floatmeasurement import FloatMeasurement
from .intmeasurement import TFBType_IntMeasurement


class AngleMeasurement(FloatMeasurement):
    @override
    def GetName(self) -> str | None:
        return "angle"

    @override
    def GetType(self) -> ScriptReference | None:
        return TFBType_AngleMeasurement

    @override
    def GetBaseType(self) -> ScriptReference | None:
        return TFBType_IntMeasurement

    @override
    def GetMax(self) -> int:
        return 0
    
    # --- end override

TFBType_AngleMeasurement = AngleMeasurement()
