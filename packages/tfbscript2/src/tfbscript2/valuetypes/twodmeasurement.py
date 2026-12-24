from typing import TYPE_CHECKING, cast, override

from ..util import to_s16

from ..scriptreference import ScriptReference

if TYPE_CHECKING:
    from .userreference import UserReference
from .intmeasurement import IntMeasurement
from .measurement import Measurement
from .valueinterface import TFBType_ValueInterface


class TwoDMeasurement(Measurement):
    class ExposeX(IntMeasurement):
        @override
        def GetName(self) -> str | None:
            return "X"

        @override
        def GetMax(self) -> int:
            return 0

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return to_s16(cast("UserReference", owner).value.i)

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return float(self.GetInt(owner))

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            cast("UserReference", owner).value.i = (
                cast("UserReference", owner).value.i & ~0xFFFF
            ) | (value & 0xFFFF)

    class ExposeY(IntMeasurement):
        @override
        def GetName(self) -> str | None:
            return "Y"

        @override
        def GetMax(self) -> int:
            return 0

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return to_s16(cast("UserReference", owner).value.i >> 16)

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return float(self.GetInt(owner))

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            cast("UserReference", owner).value.i = (
                cast("UserReference", owner).value.i & 0x0000FFFF
            ) | ((value & 0xFFFF) << 16)

    @override
    def GetName(self) -> str | None:
        return "2D"

    @override
    def GetType(self) -> ScriptReference | None:
        return TFBType_TwoDMeasurement

    @override
    def GetBaseType(self) -> ScriptReference | None:
        return TFBType_ValueInterface()

    @override
    def GetExposesOverride(self) -> list[type["ScriptReference"]]:
        return [
            TwoDMeasurement.ExposeX,
            TwoDMeasurement.ExposeY,
        ]

    @override
    def GetMax(self) -> int:
        return 0

    @override
    def GetValueType(self) -> int:
        return 0x30

    # --- end override


TFBType_TwoDMeasurement = TwoDMeasurement()
