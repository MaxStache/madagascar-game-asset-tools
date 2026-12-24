from typing import override

from .floatmeasurement import IntMeasurement


class IntPercentage(IntMeasurement):
    @override
    def GetMax(self) -> int:
        return 100
    
    # --- end override

TFBType_IntPercentage = IntPercentage()
