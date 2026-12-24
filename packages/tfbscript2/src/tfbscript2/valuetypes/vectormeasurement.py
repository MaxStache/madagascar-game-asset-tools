from typing import override

from madformats.lib.rw_basics import RW_ZERO_3D_VECTOR, RwV3d

from ..scriptreference import ScriptReference
from .anglemeasurement import AngleMeasurement
from .floatmeasurement import FloatMeasurement
from .intmeasurement import TFBType_IntMeasurement


class VectorMeasurement(FloatMeasurement):
    class VM_ExposeHeading(AngleMeasurement):
        @override
        def GetName(self) -> str | None:
            return "heading"

        @override
        def GetKind(self) -> int:
            return 0x0

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            # TODO: IMPLEMENT
            return super().GetFloat(owner)

    class VM_ExposePitch(AngleMeasurement):
        @override
        def GetName(self) -> str | None:
            return "pitch"

        @override
        def GetKind(self) -> int:
            return 0x0

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            # TODO: IMPLEMENT
            return super().GetFloat(owner)

    class VM_ExposeHorzComponent(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "horizontal distance"

        @override
        def GetKind(self) -> int:
            return 0x0

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            # TODO: IMPLEMENT
            return super().GetFloat(owner)

    class VM_ExposeVertComponent(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "vertical distance"

        @override
        def GetKind(self) -> int:
            return 0x0

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            # TODO: IMPLEMENT
            return super().GetFloat(owner)

    @override
    def GetName(self) -> str | None:
        return "distance"

    @override
    def GetType(self) -> ScriptReference | None:
        return TFBType_VectorMeasurement

    @override
    def GetBaseType(self) -> ScriptReference | None:
        return TFBType_IntMeasurement

    @override
    def GetKind(self) -> int:
        return 0x0

    @override
    def GetExposesOverride(self) -> list[type["ScriptReference"]]:
        return [
            VectorMeasurement.VM_ExposeHeading,
            VectorMeasurement.VM_ExposePitch,
            VectorMeasurement.VM_ExposeHorzComponent,
            VectorMeasurement.VM_ExposeVertComponent,
        ]

    # --- end override

    def GetVector(self, owner: ScriptReference) -> RwV3d:
        return RW_ZERO_3D_VECTOR

    def SetVector(self, vector: RwV3d, owner: ScriptReference):
        return

    # --- end virtual


TFBType_VectorMeasurement = VectorMeasurement()
