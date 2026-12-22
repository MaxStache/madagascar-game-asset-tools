from typing import override

from .intmeasurement import IntMeasurement


class BoolMeasurement(IntMeasurement):
    @override
    def GetMax(self) -> int:
        return 1

    # --- end override


TFBType_BoolMeasurement = BoolMeasurement()
