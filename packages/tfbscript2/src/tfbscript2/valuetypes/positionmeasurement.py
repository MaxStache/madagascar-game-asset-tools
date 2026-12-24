from typing import override

from madformats.lib.rw_basics import RW_ZERO_3D_VECTOR, RwV3d

from ..scriptreference import ScriptReference
from .anglemeasurement import AngleMeasurement
from .floatmeasurement import FloatMeasurement
from .vectormeasurement import TFBType_VectorMeasurement, VectorMeasurement


class PositionMeasurement(VectorMeasurement):
    class PM_ExposeFacing(AngleMeasurement):
        @override
        def GetName(self) -> str | None:
            return "facing"

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            # TODO: IMPLEMENT
            return super().GetFloat(owner)

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            # TODO: IMPLEMENT
            return super().SetFloat(value, owner)

    class PM_ExposeTilt(AngleMeasurement):
        @override
        def GetName(self) -> str | None:
            return "tilt"

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            # TODO: IMPLEMENT
            return super().GetFloat(owner)

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            # TODO: IMPLEMENT
            return super().SetFloat(value, owner)

    class PM_ExposeRoll(AngleMeasurement):
        @override
        def GetName(self) -> str | None:
            return "roll"

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            # TODO: IMPLEMENT
            return super().GetFloat(owner)

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            # TODO: IMPLEMENT
            return super().SetFloat(value, owner)

    class PM_ExposeHeading(AngleMeasurement):
        @override
        def GetName(self) -> str | None:
            return "heading from me"

    class PM_ExposePitch(AngleMeasurement):
        @override
        def GetName(self) -> str | None:
            return "pitch from me"

    class PM_ExposeViewPyramidDist(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "view pyramid distance"

        @override
        def GetKind(self) -> int:
            return 0x0

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            # TODO: IMPLEMENT
            return super().GetFloat(owner)

    @override
    def GetName(self) -> str | None:
        return "position"

    @override
    def GetType(self) -> ScriptReference | None:
        return TFBType_PositionMeasurement

    @override
    def GetBaseType(self) -> ScriptReference | None:
        return TFBType_VectorMeasurement

    @override
    def GetKind(self) -> int:
        return 0x0

    @override
    def GetExposesOverride(self) -> list[type["ScriptReference"]]:
        return [
            PositionMeasurement.PM_ExposeFacing,
            PositionMeasurement.PM_ExposeTilt,
            PositionMeasurement.PM_ExposeRoll,
            PositionMeasurement.PM_ExposeHeading,
            PositionMeasurement.PM_ExposePitch,
            VectorMeasurement.VM_ExposeHorzComponent,
            VectorMeasurement.VM_ExposeVertComponent,
            PositionMeasurement.PM_ExposeViewPyramidDist,
        ]

    @override
    def GetFloat(self, owner: ScriptReference) -> float:
        # TODO: IMPLEMENT
        return super().GetFloat(owner)

    # --- end override

    def GetFacing(self, owner: "PositionMeasurement") -> float:
        return 0

    def SetFacing(self, value: float, owner: "PositionMeasurement"):
        return

    def GetTilt(self, owner: "PositionMeasurement") -> float:
        return 0

    def SetTilt(self, value: float, owner: "PositionMeasurement"):
        return

    def GetRoll(self, owner: "PositionMeasurement") -> float:
        return 0

    def SetRoll(self, value: float, owner: "PositionMeasurement"):
        return

    def GetVelocity(self, owner: "PositionMeasurement") -> RwV3d:
        return RW_ZERO_3D_VECTOR

    def GetCarrier(self, owner: "PositionMeasurement") -> ScriptReference | None:
        return None

    # --- end virtual


TFBType_PositionMeasurement = PositionMeasurement()
