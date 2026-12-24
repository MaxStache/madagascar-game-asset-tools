from typing import TYPE_CHECKING, cast, final, override

from madformats.lib.rw_basics import RwV3d

from ..scriptreference import ScriptReference
from .boolmeasurement import BoolMeasurement
from .colormeasurement import ColorMeasurement
from .floatmeasurement import FloatMeasurement
from .intmeasurement import IntMeasurement
from .intpercentage import IntPercentage
from .placement import Placement, TFBType_Placement
from .positionmeasurement import PositionMeasurement
from .referenceset import ReferenceSet
from .vectormeasurement import TFBType_VectorMeasurement, VectorMeasurement

# from .. import globals as gs

if TYPE_CHECKING:
    from ..engine.gameactor import GameActor


class ScriptActor(Placement):
    m_unk40: int
    m_unk44: int
    m_unk48: int
    m_state: int
    m_wayPoints: "ExposeWayPoints"
    m_attachmentPoints: "ExposeAttachmentPoints"
    m_turrets: "ExposeTurrets"
    # --- end values

    # region exposes
    class ExposeHitPoints(IntMeasurement):
        @override
        def GetName(self) -> str | None:
            return "health"

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return cast("GameActor", owner).m_hitPoints

        @override
        def SetInt(self, value: int, owner: ScriptReference) -> None:
            cast("GameActor", owner).m_hitPoints = value

    class ExposeWayPoints(ReferenceSet):
        @override
        def GetName(self) -> str | None:
            return "waypoints"

        @override
        def GetBaseType(self) -> ScriptReference | None:
            return None  # TFBType_ActorWayPoint # TODO:URGENT - replace with Actor Way Point class

        @override
        def Deref(self, owner: ScriptReference, flag: int) -> ScriptReference | None:
            return cast("GameActor", owner).GetWayPoints()

    class ExposeOrigin(PositionMeasurement):
        class EO_ExposeHeading(PositionMeasurement.PM_ExposeHeading):
            @override
            def GetFloat(self, owner: ScriptReference) -> float:
                # TODO: IMPLEMENT
                return super().GetFloat(owner)

        class EO_ExposePitch(PositionMeasurement.PM_ExposePitch):
            @override
            def GetFloat(self, owner: ScriptReference) -> float:
                # TODO: IMPLEMENT
                return super().GetFloat(owner)

        class EO_ExposeHorzComponent(PositionMeasurement.VM_ExposeHorzComponent):
            @override
            def GetFloat(self, owner: ScriptReference) -> float:
                # TODO: IMPLEMENT
                return super().GetFloat(owner)

        class EO_ExposeVertComponent(PositionMeasurement.VM_ExposeVertComponent):
            @override
            def GetFloat(self, owner: ScriptReference) -> float:
                # TODO: IMPLEMENT
                return super().GetFloat(owner)

        @override
        def GetName(self) -> str | None:
            return "origin"

        @override
        def GetExposesOverride(self) -> list[type["ScriptReference"]]:
            return [
                ScriptActor.ExposeOrigin.EO_ExposeHeading,
                ScriptActor.ExposeOrigin.EO_ExposePitch,
                ScriptActor.ExposeOrigin.EO_ExposeHorzComponent,
                ScriptActor.ExposeOrigin.EO_ExposeVertComponent,
            ]

        @override
        def GetVector(self, owner: ScriptReference) -> RwV3d:
            return cast("GameActor", owner).m_origin

    class ExposeDestination(PositionMeasurement):
        class ED_ExposeHeading(PositionMeasurement.PM_ExposeHeading):
            @override
            def GetFloat(self, owner: ScriptReference) -> float:
                # TODO: IMPLEMENT
                return super().GetFloat(owner)

        class ED_ExposePitch(PositionMeasurement.PM_ExposePitch):
            @override
            def GetFloat(self, owner: ScriptReference) -> float:
                # TODO: IMPLEMENT
                return super().GetFloat(owner)

        class ED_ExposeHorzComponent(PositionMeasurement.VM_ExposeHorzComponent):
            @override
            def GetFloat(self, owner: ScriptReference) -> float:
                # TODO: IMPLEMENT
                return super().GetFloat(owner)

        class ED_ExposeVertComponent(PositionMeasurement.VM_ExposeVertComponent):
            @override
            def GetFloat(self, owner: ScriptReference) -> float:
                # TODO: IMPLEMENT
                return super().GetFloat(owner)

        @override
        def GetName(self) -> str | None:
            return "destination"

        @override
        def GetExposesOverride(self) -> list[type["ScriptReference"]]:
            return [
                ScriptActor.ExposeDestination.ED_ExposeHeading,
                ScriptActor.ExposeDestination.ED_ExposePitch,
                ScriptActor.ExposeDestination.ED_ExposeHorzComponent,
                ScriptActor.ExposeDestination.ED_ExposeVertComponent,
            ]

        @override
        def GetVector(self, owner: ScriptReference) -> RwV3d:
            return cast("GameActor", owner).m_destination

        @override
        def SetVector(self, vector: RwV3d, owner: ScriptReference):
            cast("GameActor", owner).m_destination = vector

    class ExposeHeadingObsolete(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "heading (OBSOLETE)"

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            # TODO: IMPLEMENT
            return super().GetFloat(owner)

        @override
        def GetKind(self) -> int:
            return 0

    class ExposeFacingObsolete(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "facing (OBSOLETE)"

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            # TODO: IMPLEMENT
            return super().GetFloat(owner)

        @override
        def GetKind(self) -> int:
            return 0

    class ExposeSpeed(VectorMeasurement):
        class ES_ExposeHeading(VectorMeasurement.VM_ExposeHeading):
            @override
            def GetFloat(self, owner: ScriptReference) -> float:
                # TODO: IMPLEMENT
                return super().GetFloat(owner)

        class ES_ExposePitch(VectorMeasurement.VM_ExposePitch):
            @override
            def GetFloat(self, owner: ScriptReference) -> float:
                # TODO: IMPLEMENT
                return super().GetFloat(owner)

        class ES_ExposeHorzComponent(VectorMeasurement.VM_ExposeHorzComponent):
            @override
            def GetFloat(self, owner: ScriptReference) -> float:
                # TODO: IMPLEMENT
                return super().GetFloat(owner)

        class ES_ExposeVertComponent(VectorMeasurement.VM_ExposeVertComponent):
            @override
            def GetFloat(self, owner: ScriptReference) -> float:
                # TODO: IMPLEMENT
                return super().GetFloat(owner)

        @override
        def GetName(self) -> str | None:
            return "current speed"

        @override
        def GetBaseType(self) -> ScriptReference | None:
            return TFBType_VectorMeasurement

        @override
        def GetKind(self) -> int:
            return 0

        @override
        def GetExposesOverride(self) -> list[type["ScriptReference"]]:
            return [
                ScriptActor.ExposeSpeed.ES_ExposeHeading,
                ScriptActor.ExposeSpeed.ES_ExposePitch,
                ScriptActor.ExposeSpeed.ES_ExposeHorzComponent,
                ScriptActor.ExposeSpeed.ES_ExposeVertComponent,
            ]

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            # TODO: Implement
            return super().GetFloat(owner)

        @override
        def GetVector(self, owner: ScriptReference) -> RwV3d:
            # TODO: Implement
            return super().GetVector(owner)

        @override
        def SetVector(self, vector: RwV3d, owner: ScriptReference):
            # TODO: Implement
            return super().SetVector(vector, owner)

    class ExposeAltitude(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "altitude"

        @override
        def GetKind(self) -> int:
            return 0

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            # TODO: IMPLEMENT
            return super().GetFloat(owner)

    class ExposeAttachmentPoints(ReferenceSet):
        @override
        def GetName(self) -> str | None:
            return "attach points"

        @override
        def GetBaseType(self) -> ScriptReference | None:
            return None  # TFBType_ActorAttachment # TODO:URGENT - replace with Actor Attachment class

        @override
        def Deref(self, owner: ScriptReference, flag: int) -> ScriptReference | None:
            return cast("GameActor", owner).GetAttachmentPoints()

    class ExposeFadePercent(IntPercentage):
        @override
        def GetName(self) -> str | None:
            return "activation range fade percent"

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return cast("GameActor", owner).m_fadePercent

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            # TODO: Implement
            return super().SetInt(value, owner)

    class ExposeActivationRange(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "activation range"

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return cast("GameActor", owner).m_activationRange

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            # TODO: Implement
            return super().SetFloat(value, owner)

    class ExposeDeactivationRange(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "deactivation range"

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return cast("GameActor", owner).m_deactivationRange

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            cast("GameActor", owner).m_deactivationRange = value

    class ExposeClones(ReferenceSet):
        @override
        def GetName(self) -> str | None:
            return "clones"

        @override
        def GetBaseType(self) -> ScriptReference | None:
            return TFBType_ScriptActor()

        @override
        def Deref(self, owner: ScriptReference, flag: int) -> ScriptReference | None:
            return cast("GameActor", owner).m_clones

    class ExposeGroundSpeed(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "ground top speed"

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return cast("GameActor", owner).m_groundSpeed

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            cast("GameActor", owner).m_groundSpeed = value

    class ExposeGroundTurnRate(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "ground turn rate"

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return cast("GameActor", owner).m_groundTurnRate

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            cast("GameActor", owner).m_groundTurnRate = value

    class ExposeGroundAccel(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "ground acceleration"

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return cast("GameActor", owner).m_groundAccel

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            cast("GameActor", owner).m_groundAccel = value

    class ExposeGroundDecel(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "ground deceleration"

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return cast("GameActor", owner).m_groundDecel

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            cast("GameActor", owner).m_groundDecel = value

    class ExposeMoveType(IntMeasurement):
        @override
        def GetName(self) -> str | None:
            return "move type"

        @override
        def GetMax(self) -> int:
            return 4

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return cast("GameActor", owner).m_moveType

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            cast("GameActor", owner).m_moveType = value

    class ExposeAirSpeed(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "air top speed"

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return cast("GameActor", owner).m_airSpeed

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            cast("GameActor", owner).m_airSpeed = value

    class ExposeAirTurnRate(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "air turn rate"

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return cast("GameActor", owner).m_airTurnRate

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            cast("GameActor", owner).m_airTurnRate = value

    class ExposeAirAccel(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "air acceleration"

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return cast("GameActor", owner).m_airAccel

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            cast("GameActor", owner).m_airAccel = value

    class ExposeAirDecel(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "air deceleration"

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return cast("GameActor", owner).m_airDecel

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            cast("GameActor", owner).m_airDecel = value

    class ExposeJumpDelay(IntMeasurement):
        @override
        def GetName(self) -> str | None:
            return "jump delay"

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return cast("GameActor", owner).m_jumpDelay

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            cast("GameActor", owner).m_jumpDelay = value

    class ExposeInitialJumpVelocity(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "initial jump velocity"

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return cast("GameActor", owner).m_initialJumpVelocity

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            cast("GameActor", owner).m_initialJumpVelocity = value

    class ExposeCoastFrames(IntMeasurement):
        @override
        def GetName(self) -> str | None:
            return "jump coast frames"

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return cast("GameActor", owner).m_coastFrames

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            cast("GameActor", owner).m_coastFrames = value

    class ExposeUpSpeed(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "up top speed"

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return cast("GameActor", owner).m_upSpeed

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            cast("GameActor", owner).m_upSpeed = value

    class ExposeUpAccel(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "up acceleration"

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return cast("GameActor", owner).m_upAccel

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            cast("GameActor", owner).m_upAccel = value

    class ExposeDownSpeed(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "down top speed"

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return cast("GameActor", owner).m_downSpeed

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            cast("GameActor", owner).m_downSpeed = value

    class ExposeDownAccel(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "down acceleration"

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return cast("GameActor", owner).m_downAccel

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            cast("GameActor", owner).m_downAccel = value

    class ExposeAnimationRate(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "animation rate multiplier"

        @override
        def GetMax(self) -> int:
            return 0

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            # TODO: Implement
            return super().GetFloat(owner)

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            # TODO: Implement
            return super().SetFloat(value, owner)

    class ExposeWeight(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "weight"

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return cast("GameActor", owner).m_weight

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            cast("GameActor", owner).m_weight = value

    class ExposeBounceRestitution(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "bounce restitution"

        @override
        def GetMax(self) -> int:
            return 0

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return cast("GameActor", owner).m_bounceRestitution

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            cast("GameActor", owner).m_bounceRestitution = value

    class ExposeXOffset(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "X offset"

        @override
        def GetMax(self) -> int:
            return 0

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return cast("GameActor", owner).m_xOffset

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            # TODO: Implement
            return super().SetFloat(value, owner)

    class ExposeYOffset(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "Y offset"

        @override
        def GetMax(self) -> int:
            return 0

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return cast("GameActor", owner).m_yOffset

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            # TODO: Implement
            return super().SetFloat(value, owner)

    class ExposeZOffset(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "Z offset"

        @override
        def GetMax(self) -> int:
            return 0

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return cast("GameActor", owner).m_zOffset

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            # TODO: Implement
            return super().SetFloat(value, owner)

    class ExposeXExtent(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "W extent"

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return cast("GameActor", owner).m_xExtent

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            # TODO: Implement
            return super().SetFloat(value, owner)

    class ExposeYExtent(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "L extent"

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return cast("GameActor", owner).m_yExtent

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            # TODO: Implement
            return super().SetFloat(value, owner)

    class ExposeZExtent(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "H extent"

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return cast("GameActor", owner).m_zExtent

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            # TODO: Implement
            return super().SetFloat(value, owner)

    class ExposeConeAngle(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "cone angle"

        @override
        def GetMax(self) -> int:
            return 360

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return cast("GameActor", owner).m_coneAngle

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            cast("GameActor", owner).m_coneAngle = value

    class ExposeConeLength(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "cone length"

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return cast("GameActor", owner).m_coneAngle

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            cast("GameActor", owner).m_coneAngle = value

    class ExposeSweepAngle(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "cone sweep offset"

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return cast("GameActor", owner).m_sweepAngle

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            cast("GameActor", owner).m_sweepAngle = value

    class ExposeBlipColor(ColorMeasurement):
        class BC_ExposeR(IntMeasurement):
            @override
            def GetName(self) -> str | None:
                return "red"

            @override
            def GetMax(self) -> int:
                return 0xFF  # 255

            @override
            def GetInt(self, owner: ScriptReference) -> int:
                return cast("GameActor", owner).m_blipColor.r

            @override
            def SetInt(self, value: int, owner: ScriptReference):
                cast("GameActor", owner).m_blipColor.b = value

        class BC_ExposeG(IntMeasurement):
            @override
            def GetName(self) -> str | None:
                return "green"

            @override
            def GetMax(self) -> int:
                return 0xFF  # 255

            @override
            def GetInt(self, owner: ScriptReference) -> int:
                return cast("GameActor", owner).m_blipColor.g

            @override
            def SetInt(self, value: int, owner: ScriptReference):
                cast("GameActor", owner).m_blipColor.g = value

        class BC_ExposeB(IntMeasurement):
            @override
            def GetName(self) -> str | None:
                return "blue"

            @override
            def GetMax(self) -> int:
                return 0xFF  # 255

            @override
            def GetInt(self, owner: ScriptReference) -> int:
                return cast("GameActor", owner).m_blipColor.b

            @override
            def SetInt(self, value: int, owner: ScriptReference):
                cast("GameActor", owner).m_blipColor.b = value

        class BC_ExposeA(IntMeasurement):
            @override
            def GetName(self) -> str | None:
                return "alpha"

            @override
            def GetMax(self) -> int:
                return 0xFF  # 255

            @override
            def GetInt(self, owner: ScriptReference) -> int:
                return cast("GameActor", owner).m_blipColor.a

            @override
            def SetInt(self, value: int, owner: ScriptReference):
                cast("GameActor", owner).m_blipColor.a = value

        @override
        def GetName(self) -> str | None:
            return "blip color"

        @override
        def GetExposesOverride(self) -> list[type["ScriptReference"]]:
            return [
                ScriptActor.ExposeBlipColor.BC_ExposeR,
                ScriptActor.ExposeBlipColor.BC_ExposeG,
                ScriptActor.ExposeBlipColor.BC_ExposeB,
                ScriptActor.ExposeBlipColor.BC_ExposeA,
            ]

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return cast("GameActor", owner).m_blipColor.to_int()

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            cast("GameActor", owner).m_blipColor.from_int(value)

    class ExposeConeColor(ColorMeasurement):
        class CC_ExposeR(IntMeasurement):
            @override
            def GetName(self) -> str | None:
                return "red"

            @override
            def GetMax(self) -> int:
                return 0xFF  # 255

            @override
            def GetInt(self, owner: ScriptReference) -> int:
                return cast("GameActor", owner).m_coneColor.r

            @override
            def SetInt(self, value: int, owner: ScriptReference):
                cast("GameActor", owner).m_coneColor.r = value

        class CC_ExposeG(IntMeasurement):
            @override
            def GetName(self) -> str | None:
                return "green"

            @override
            def GetMax(self) -> int:
                return 0xFF  # 255

            @override
            def GetInt(self, owner: ScriptReference) -> int:
                return cast("GameActor", owner).m_coneColor.g

            @override
            def SetInt(self, value: int, owner: ScriptReference):
                cast("GameActor", owner).m_coneColor.g = value

        class CC_ExposeB(IntMeasurement):
            @override
            def GetName(self) -> str | None:
                return "blue"

            @override
            def GetMax(self) -> int:
                return 0xFF  # 255

            @override
            def GetInt(self, owner: ScriptReference) -> int:
                return cast("GameActor", owner).m_coneColor.b

            @override
            def SetInt(self, value: int, owner: ScriptReference):
                cast("GameActor", owner).m_coneColor.b = value

        class CC_ExposeA(IntMeasurement):
            @override
            def GetName(self) -> str | None:
                return "alpha"

            @override
            def GetMax(self) -> int:
                return 0xFF  # 255

            @override
            def GetInt(self, owner: ScriptReference) -> int:
                return cast("GameActor", owner).m_coneColor.a

            @override
            def SetInt(self, value: int, owner: ScriptReference):
                cast("GameActor", owner).m_coneColor.a = value

        @override
        def GetName(self) -> str | None:
            return "cone color"

        @override
        def GetExposesOverride(self) -> list[type["ScriptReference"]]:
            return [
                ScriptActor.ExposeConeColor.CC_ExposeR,
                ScriptActor.ExposeConeColor.CC_ExposeG,
                ScriptActor.ExposeConeColor.CC_ExposeB,
                ScriptActor.ExposeConeColor.CC_ExposeA,
            ]

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return cast("GameActor", owner).m_coneColor.to_int()

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            cast("GameActor", owner).m_coneColor.from_int(value)

    class ExposeSolidCollider(BoolMeasurement):
        @override
        def GetName(self) -> str | None:
            return "solid collision"

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return cast("GameActor", owner).IsSolidCollider()

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            # TODO: Implement
            return super().SetInt(value, owner)

    class ExposeWallCollision(BoolMeasurement):
        @override
        def GetName(self) -> str | None:
            return "wall collision"

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return cast("GameActor", owner).m_flags >> 2 & 1

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            # TODO: Implement
            return super().SetInt(value, owner)

    class ExposeVisibleOnRadar(BoolMeasurement):
        @override
        def GetName(self) -> str | None:
            return "visible on radar"

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return cast("GameActor", owner).m_flags >> 4 & 1

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            # TODO: Implement
            return super().SetInt(value, owner)

    class ExposeWallClimber(BoolMeasurement):
        @override
        def GetName(self) -> str | None:
            return "wall climber"

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return cast("GameActor", owner).m_flags >> 1 & 1

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            # TODO: Implement
            return super().SetInt(value, owner)

    class ExposeIgnoresCutScenes(BoolMeasurement):
        @override
        def GetName(self) -> str | None:
            return "cut-scene ignore"

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return cast("GameActor", owner).m_flags >> 5 & 1

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            # TODO: Implement
            return super().SetInt(value, owner)

    class ExposeIgnoresGroundColor(BoolMeasurement):
        @override
        def GetName(self) -> str | None:
            return "ignores ground color"

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return cast("GameActor", owner).m_flags >> 6 & 1

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            # TODO: Implement
            return super().SetInt(value, owner)

    class ExposeGroundTilter(BoolMeasurement):
        @override
        def GetName(self) -> str | None:
            return "tilts with ground"

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return cast("GameActor", owner).m_flags >> 7 & 1

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            # TODO: Implement
            return super().SetInt(value, owner)

    class ExposeNoShadow(BoolMeasurement):
        @override
        def GetName(self) -> str | None:
            return "no shadow"

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return cast("GameActor", owner).m_flags >> 4 & 1

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            # TODO: Implement
            return super().SetInt(value, owner)

    class ExposeID(IntMeasurement):
        @override
        def GetName(self) -> str | None:
            return "ID"

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return cast("GameActor", owner).m_id

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            cast("GameActor", owner).m_id = value

    class ExposeMeshCollider(BoolMeasurement):
        @override
        def GetName(self) -> str | None:
            return "mesh collider"

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return cast("GameActor", owner).IsMeshCollider()

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            # TODO: Implement
            return super().SetInt(value, owner)

    class ExposeMeshCollidee(BoolMeasurement):
        @override
        def GetName(self) -> str | None:
            return "triangles collide"

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return cast("GameActor", owner).IsMeshCollidee()

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            # TODO: Implement
            return super().SetInt(value, owner)

    class ExposeTintColor(ColorMeasurement):
        class TC_ExposeR(IntMeasurement):
            @override
            def GetName(self) -> str | None:
                return "red"

            @override
            def GetMax(self) -> int:
                return 0xFF  # 255

            @override
            def GetInt(self, owner: ScriptReference) -> int:
                return cast("GameActor", owner).m_tintColor.r

            @override
            def SetInt(self, value: int, owner: ScriptReference):
                cast("GameActor", owner).m_tintColor.r = value

        class TC_ExposeG(IntMeasurement):
            @override
            def GetName(self) -> str | None:
                return "green"

            @override
            def GetMax(self) -> int:
                return 0xFF  # 255

            @override
            def GetInt(self, owner: ScriptReference) -> int:
                return cast("GameActor", owner).m_tintColor.g

            @override
            def SetInt(self, value: int, owner: ScriptReference):
                cast("GameActor", owner).m_tintColor.g = value

        class TC_ExposeB(IntMeasurement):
            @override
            def GetName(self) -> str | None:
                return "blue"

            @override
            def GetMax(self) -> int:
                return 0xFF  # 255

            @override
            def GetInt(self, owner: ScriptReference) -> int:
                return cast("GameActor", owner).m_tintColor.b

            @override
            def SetInt(self, value: int, owner: ScriptReference):
                cast("GameActor", owner).m_tintColor.b = value

        class TC_ExposeA(IntMeasurement):
            @override
            def GetName(self) -> str | None:
                return "alpha"

            @override
            def GetMax(self) -> int:
                return 0xFF  # 255

            @override
            def GetInt(self, owner: ScriptReference) -> int:
                return cast("GameActor", owner).m_tintColor.a

            @override
            def SetInt(self, value: int, owner: ScriptReference):
                cast("GameActor", owner).m_tintColor.a = value

        @override
        def GetName(self) -> str | None:
            return "tint color"

        @override
        def GetExposesOverride(self) -> list[type["ScriptReference"]]:
            return [
                ScriptActor.ExposeTintColor.TC_ExposeR,
                ScriptActor.ExposeTintColor.TC_ExposeG,
                ScriptActor.ExposeTintColor.TC_ExposeB,
                ScriptActor.ExposeTintColor.TC_ExposeA,
            ]

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return cast("GameActor", owner).m_tintColor.to_int()

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            cast("GameActor", owner).m_tintColor.from_int(value)

    class ExposeTurrets(ReferenceSet):
        @override
        def GetName(self) -> str | None:
            return "turrets"

        @override
        def GetBaseType(self) -> ScriptReference | None:
            return None  # TFBType_ActorTurret # TODO:URGENT - replace with Actor Turret class

        @override
        def Deref(self, owner: ScriptReference, flag: int) -> ScriptReference | None:
            return cast("GameActor", owner).GetTurrets()

    # endregion

    @override
    def GetName(self) -> str | None:
        return "actor"

    @override
    def GetType(self) -> ScriptReference | None:
        return TFBType_ScriptActor()

    @override
    def GetBaseType(self) -> ScriptReference | None:
        return TFBType_Placement

    @override
    def GetExposesOverride(self) -> list[type["ScriptReference"]]:
        return [
            ScriptActor.ExposeHitPoints,
            ScriptActor.ExposeWayPoints,
            ScriptActor.ExposeOrigin,
            ScriptActor.ExposeDestination,
            ScriptActor.ExposeHeadingObsolete,
            ScriptActor.ExposeFacingObsolete,
            ScriptActor.ExposeSpeed,
            ScriptActor.ExposeAltitude,
            ScriptActor.ExposeAttachmentPoints,
            ScriptActor.ExposeFadePercent,
            ScriptActor.ExposeActivationRange,
            ScriptActor.ExposeDeactivationRange,
            ScriptActor.ExposeClones,
            ScriptActor.ExposeGroundSpeed,
            ScriptActor.ExposeGroundTurnRate,
            ScriptActor.ExposeGroundAccel,
            ScriptActor.ExposeGroundDecel,
            ScriptActor.ExposeMoveType,
            ScriptActor.ExposeAirSpeed,
            ScriptActor.ExposeAirTurnRate,
            ScriptActor.ExposeAirAccel,
            ScriptActor.ExposeAirDecel,
            ScriptActor.ExposeJumpDelay,
            ScriptActor.ExposeInitialJumpVelocity,
            ScriptActor.ExposeCoastFrames,
            ScriptActor.ExposeUpSpeed,
            ScriptActor.ExposeUpAccel,
            ScriptActor.ExposeDownSpeed,
            ScriptActor.ExposeDownAccel,
            ScriptActor.ExposeAnimationRate,
            ScriptActor.ExposeWeight,
            ScriptActor.ExposeBounceRestitution,
            ScriptActor.ExposeXOffset,
            ScriptActor.ExposeYOffset,
            ScriptActor.ExposeZOffset,
            ScriptActor.ExposeXExtent,
            ScriptActor.ExposeYExtent,
            ScriptActor.ExposeZExtent,
            ScriptActor.ExposeConeAngle,
            ScriptActor.ExposeConeLength,
            ScriptActor.ExposeSweepAngle,
            ScriptActor.ExposeBlipColor,
            ScriptActor.ExposeConeColor,
            ScriptActor.ExposeSolidCollider,
            ScriptActor.ExposeWallCollision,
            ScriptActor.ExposeVisibleOnRadar,
            ScriptActor.ExposeWallClimber,
            ScriptActor.ExposeIgnoresCutScenes,
            ScriptActor.ExposeIgnoresGroundColor,
            ScriptActor.ExposeGroundTilter,
            ScriptActor.ExposeNoShadow,
            ScriptActor.ExposeID,
            ScriptActor.ExposeMeshCollider,
            ScriptActor.ExposeMeshCollidee,
            ScriptActor.ExposeTintColor,
            ScriptActor.ExposeTurrets,
        ]

    @override
    def ResetStatics(self) -> None:
        # TODO: Implement
        # from .valueslide import GetActiveSlides
        # from .cutscene import GetCutSceneContext, RestoreActorFromCutScene, UpdateCutSceneInputLockout
        # from .animmapmeasurement import TFBType_AnimMapMeasurement

        # for _, slide in GetActiveSlides().data:
        #    cast("ValueSlide", slide).targets.Clear()
        # GetActiveSlides().Clear()

        # while GetCutSceneContext(0).mode != 2:
        #    ctx = GetCutSceneContext(0)
        #    ctx.mode = 2
        #    while ctx.actors.data:
        #        RestoreActorFromCutScene(cast("GameActor", ctx.actors.data[0][1]))
        #    ctx.actors.Clear()
        #    ctx.id = 0
        #    GetCutSceneContext(-1)
        #    UpdateCutSceneInputLockout()

        # TFBType_AnimMapMeasurement()

        # ResetActorSet(TFBType_ExposePlayerSet())
        # ResetActorSet(TFBType_ExposeNPCsSet())
        # ResetActorSet(TFBType_ExposeInactiveSet())
        # ResetActorSet(TFBType_ExposeDeadSet())
        return

    @override
    def GetVector(self, owner: ScriptReference) -> RwV3d:
        # TODO: Implement
        return super().GetVector(owner)

    @override
    def GetVelocity(self, owner: PositionMeasurement) -> RwV3d:
        return cast("GameActor", owner).m_velocity

    # --- end override

    @final
    def GetWayPoints(self) -> ExposeWayPoints:
        return self.m_wayPoints

    @final
    def GetAttachmentPoints(self) -> ExposeAttachmentPoints:
        return self.m_attachmentPoints

    @final
    def GetTurrets(self) -> ExposeTurrets:
        return self.m_turrets


# region proto getters

_actorType: ScriptActor | None = None
_actorTypeRegistered: bool = False


def TFBType_ScriptActor() -> ScriptActor:
    global _actorType, _actorTypeRegistered
    if _actorType is None:
        _actorType = ScriptActor()
    if not _actorTypeRegistered:
        _actorTypeRegistered = True
        ActorRegHelper().Run()
    return _actorType


class ActorRegHelper:
    def Run(self):
        from ..opcodes.actorplayanim import TFBType_ActorPlayAnim

        TFBType_ActorPlayAnim.ResolveOrDeclareSymbol(TFBType_ScriptActor(), None, None)
        # TFBType_ActorMoveTo.ResolveOrDeclareSymbol(TFBType_ScriptActor(), None, None)
        # TFBType_ActorTeleportTo.ResolveOrDeclareSymbol(TFBType_ScriptActor(), None, None)
        # TFBType_ActorTurnTo.ResolveOrDeclareSymbol(TFBType_ScriptActor(), None, None)
        # TFBType_ActorRunAsPlayer.ResolveOrDeclareSymbol(TFBType_ScriptActor(), None, None)
        # TFBType_ActorMoveFrom.ResolveOrDeclareSymbol(TFBType_ScriptActor(), None, None)
        # TFBType_CheckFOV.ResolveOrDeclareSymbol(TFBType_ScriptActor(), None, None)
        # TFBType_ActorCutScene.ResolveOrDeclareSymbol(TFBType_ScriptActor(), None, None)

        TFBType_ScriptActor().ResetStatics()


# endregion
