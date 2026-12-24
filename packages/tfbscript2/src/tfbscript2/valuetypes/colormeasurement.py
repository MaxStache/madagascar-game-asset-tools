from typing import TYPE_CHECKING, cast, override

from ..scriptreference import ScriptReference

if TYPE_CHECKING:
    from .userreference import UserReference
from .intmeasurement import IntMeasurement
from .measurement import Measurement
from .valueinterface import TFBType_ValueInterface


class ColorMeasurement(Measurement):
    class ExposeR(IntMeasurement):
        @override
        def GetName(self) -> str | None:
            return "red"

        @override
        def GetMax(self) -> int:
            return 0xFF  # 255

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return cast("UserReference", owner).value.rgba.r

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            cast("UserReference", owner).value.rgba.r = value

    class ExposeG(IntMeasurement):
        @override
        def GetName(self) -> str | None:
            return "green"

        @override
        def GetMax(self) -> int:
            return 0xFF  # 255

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return cast("UserReference", owner).value.rgba.g

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            cast("UserReference", owner).value.rgba.g = value

    class ExposeB(IntMeasurement):
        @override
        def GetName(self) -> str | None:
            return "blue"

        @override
        def GetMax(self) -> int:
            return 0xFF  # 255

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return cast("UserReference", owner).value.rgba.b

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            cast("UserReference", owner).value.rgba.b = value

    class ExposeA(IntMeasurement):
        @override
        def GetName(self) -> str | None:
            return "alpha"

        @override
        def GetMax(self) -> int:
            return 0xFF  # 255

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return cast("UserReference", owner).value.rgba.a

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            cast("UserReference", owner).value.rgba.a = value

    @override
    def GetName(self) -> str | None:
        return "color"

    @override
    def GetType(self) -> ScriptReference | None:
        return TFBType_ColorMeasurement

    @override
    def GetBaseType(self) -> ScriptReference | None:
        return TFBType_ValueInterface()

    @override
    def GetExposesOverride(self) -> list[type["ScriptReference"]]:
        return [
            ColorMeasurement.ExposeR,
            ColorMeasurement.ExposeG,
            ColorMeasurement.ExposeB,
            ColorMeasurement.ExposeA,
        ]

    @override
    def GetMax(self) -> int:
        return 0

    @override
    def GetValueType(self) -> int:
        return 0x20

    # --- end override


TFBType_ColorMeasurement = ColorMeasurement()
