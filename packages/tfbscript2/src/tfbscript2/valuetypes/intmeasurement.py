from typing import override

from ..scriptreference import ScriptReference
from .measurement import Measurement


class IntMeasurement(Measurement):
    @override
    def GetType(self) -> ScriptReference | None:
        return TFBType_IntMeasurement

    # --- end override


TFBType_IntMeasurement = IntMeasurement()
