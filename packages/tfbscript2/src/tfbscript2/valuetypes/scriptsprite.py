from typing import TYPE_CHECKING, cast, override

from madformats.lib.rw_basics import RwV3d

from ..util import to_s16, to_s32

from ..valuetypes.intmeasurement import IntMeasurement
from ..valuetypes.twodmeasurement import TwoDMeasurement
from ..valuetypes.colormeasurement import ColorMeasurement
from ..valuetypes.anglemeasurement import AngleMeasurement
from ..valuetypes.boolmeasurement import BoolMeasurement

from ..valuetypes.referenceset import ReferenceSet

from ..valuetypes.placement import Placement, TFBType_Placement

from ..constants import FLT_MAX_F32

from ..scriptreference import ScriptReference
# from .. import globals as gs

if TYPE_CHECKING:
    from ..engine.gamesprite import GameSprite


def Sprite_RemoveFromSpawnersAndClear(set_: ReferenceSet) -> None:
    for _, member in set_.data:
        spawner = cast("ScriptSprite", member).GetSpawner()
        if spawner is not None and spawner.m_clones.Remove(member):
            spawner.ChangeRefCount(-1)

    set_.Clear()


class ScriptSprite(Placement):
    m_unk40: tuple[int, int, int]
    m_state: int
    m_kind: int
    m_justification: int
    m_unk4E: int
    m_priority: int
    m_data: int
    # --- end values

    def __init__(self) -> None:
        super().__init__()
        self.m_unk40 = (0, 0, 0)
        self.m_kind = 0
        self.m_justification = 0
        self.m_priority = 0
        self.m_data = 0

    # region exposes

    class ExposeData(IntMeasurement):
        @override
        def GetName(self) -> str | None:
            return "data"

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return cast("GameSprite", owner).m_data

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            cast("GameSprite", owner).m_data = value
            # TODO: Implement: if kind 1 or 2: owner.InvalidateDrawOrder()

    class ExposeLocation(TwoDMeasurement):
        class EL_ExposeX(IntMeasurement):
            @override
            def GetName(self) -> str | None:
                return "X"

            @override
            def GetMax(self) -> int:
                return 0

            @override
            def GetInt(self, owner: ScriptReference) -> int:
                return int(cast("GameSprite", owner).location.x)

            @override
            def GetFloat(self, owner: ScriptReference) -> float:
                return float(to_s16(self.GetInt(owner)))

            @override
            def SetInt(self, value: int, owner: ScriptReference):
                cast("GameSprite", owner).location.y = FLT_MAX_F32
                cast("GameSprite", owner).location.x = float(to_s16(value))
                # TODO: owner.InvalidateDrawOrder()

        class EL_ExposeY(IntMeasurement):
            @override
            def GetName(self) -> str | None:
                return "Y"

            @override
            def GetMax(self) -> int:
                return 0

            @override
            def GetInt(self, owner: ScriptReference) -> int:
                return int(cast("GameSprite", owner).location.z)

            @override
            def GetFloat(self, owner: ScriptReference) -> float:
                return float(to_s16(self.GetInt(owner)))

            @override
            def SetInt(self, value: int, owner: ScriptReference):
                cast("GameSprite", owner).location.y = FLT_MAX_F32
                cast("GameSprite", owner).location.z = float(to_s16(value))
                # TODO: owner.InvalidateDrawOrder()

        @override
        def GetName(self) -> str | None:
            return "location"

        @override
        def GetExposesOverride(self) -> list[type["ScriptReference"]]:
            return [
                ScriptSprite.ExposeLocation.EL_ExposeX,
                ScriptSprite.ExposeLocation.EL_ExposeY,
            ]

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            x = int(cast("GameSprite", owner).location.x) & 0xFFFF
            y = int(cast("GameSprite", owner).location.z) & 0xFFFF
            return to_s32((y << 16) | x)

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            x = to_s16(value)
            y = to_s16(value >> 16)
            cast("GameSprite", owner).location.x = float(x)
            cast("GameSprite", owner).location.z = float(y)
            cast("GameSprite", owner).location.y = FLT_MAX_F32
            # TODO: Owner.InvalidateDrawOrder()

    class ExposeScales(TwoDMeasurement):
        class ES_ExposeX(IntMeasurement):
            @override
            def GetName(self) -> str | None:
                return "Horz"

            @override
            def GetMax(self) -> int:
                return 0

            @override
            def GetInt(self, owner: ScriptReference) -> int:
                return int(cast("GameSprite", owner).scalePercent[0])

            @override
            def GetFloat(self, owner: ScriptReference) -> float:
                return float(to_s16(self.GetInt(owner)))

            @override
            def SetInt(self, value: int, owner: ScriptReference):
                cast("GameSprite", owner).scalePercent[0] = to_s16(value)
                cast("GameSprite", owner).scaleX = float(to_s16(value)) * 0.01
                # TODO: cast("GameSprite", owner).InvalidateDrawOrder()

        class ES_ExposeY(IntMeasurement):
            @override
            def GetName(self) -> str | None:
                return "Vert"

            @override
            def GetMax(self) -> int:
                return 0

            @override
            def GetInt(self, owner: ScriptReference) -> int:
                return int(cast("GameSprite", owner).scalePercent[1])

            @override
            def GetFloat(self, owner: ScriptReference) -> float:
                return float(to_s16(self.GetInt(owner)))

            @override
            def SetInt(self, value: int, owner: ScriptReference):
                cast("GameSprite", owner).scalePercent[1] = to_s16(value)
                cast("GameSprite", owner).scaleY = float(to_s16(value)) * 0.01
                # TODO: owner.InvalidateDrawOrder()

        @override
        def GetName(self) -> str | None:
            return "scales"

        @override
        def GetExposesOverride(self) -> list[type["ScriptReference"]]:
            return [
                ScriptSprite.ExposeScales.ES_ExposeX,
                ScriptSprite.ExposeScales.ES_ExposeY,
            ]

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            x = int(cast("GameSprite", owner).scalePercent[0]) & 0xFFFF
            y = int(cast("GameSprite", owner).scalePercent[1]) & 0xFFFF
            return to_s32((y << 16) | x)

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            cast("GameSprite", owner).scalePercent[0] = to_s16(value)
            cast("GameSprite", owner).scalePercent[1] = to_s16(value >> 16)
            cast("GameSprite", owner).scaleX = (
                float(cast("GameSprite", owner).scalePercent[0]) * 0.01
            )
            cast("GameSprite", owner).scaleY = (
                float(cast("GameSprite", owner).scalePercent[1]) * 0.01
            )
            # TODO: cast("GameSprite", owner).InvalidateDrawOrder()

    class ExposeRotation(AngleMeasurement):
        @override
        def GetName(self) -> str | None:
            return "rotation"

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return cast("GameSprite", owner).rotation

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            cast("GameSprite", owner).rotation = value
            # TODO: cast("GameSprite", owner).InvalidateDrawOrder()

    class ExposeTint(ColorMeasurement):
        class T_ExposeR(IntMeasurement):
            @override
            def GetName(self) -> str | None:
                return "red"

            @override
            def GetMax(self) -> int:
                return 0xFF  # 255

            @override
            def GetInt(self, owner: ScriptReference) -> int:
                return cast("GameSprite", owner).tint.r

            @override
            def SetInt(self, value: int, owner: ScriptReference):
                cast("GameSprite", owner).tint.r = value
                # TODO: cast("GameSprite", owner).InvalidateDrawOrder()

        class T_ExposeG(IntMeasurement):
            @override
            def GetName(self) -> str | None:
                return "green"

            @override
            def GetMax(self) -> int:
                return 0xFF  # 255

            @override
            def GetInt(self, owner: ScriptReference) -> int:
                return cast("GameSprite", owner).tint.g

            @override
            def SetInt(self, value: int, owner: ScriptReference):
                cast("GameSprite", owner).tint.g = value
                # TODO: cast("GameSprite", owner).InvalidateDrawOrder()

        class T_ExposeB(IntMeasurement):
            @override
            def GetName(self) -> str | None:
                return "blue"

            @override
            def GetMax(self) -> int:
                return 0xFF  # 255

            @override
            def GetInt(self, owner: ScriptReference) -> int:
                return cast("GameSprite", owner).tint.b

            @override
            def SetInt(self, value: int, owner: ScriptReference):
                cast("GameSprite", owner).tint.b = value
                # TODO: cast("GameSprite", owner).InvalidateDrawOrder()

        class T_ExposeA(IntMeasurement):
            @override
            def GetName(self) -> str | None:
                return "alpha"

            @override
            def GetMax(self) -> int:
                return 0xFF  # 255

            @override
            def GetInt(self, owner: ScriptReference) -> int:
                return cast("GameSprite", owner).tint.a

            @override
            def SetInt(self, value: int, owner: ScriptReference):
                cast("GameSprite", owner).tint.a = value
                # TODO: cast("GameSprite", owner).InvalidateDrawOrder()

        @override
        def GetName(self) -> str | None:
            return "tint"

        @override
        def GetExposesOverride(self) -> list[type["ScriptReference"]]:
            return [
                ScriptSprite.ExposeTint.T_ExposeR,
                ScriptSprite.ExposeTint.T_ExposeG,
                ScriptSprite.ExposeTint.T_ExposeB,
                ScriptSprite.ExposeTint.T_ExposeA,
            ]

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return cast("GameSprite", owner).tint.to_int()

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            cast("GameSprite", owner).tint.from_int(value)
            # TODO: cast("GameSprite", owner).InvalidateDrawOrder()

    class ExposeJustification(IntMeasurement):
        @override
        def GetName(self) -> str | None:
            return "justification"

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return cast("GameSprite", owner).m_justification

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            cast("GameSprite", owner).justification = value
            cast("GameSprite", owner).m_justification = value
            # TODO: Implement: if kind 1 or 2: owner.InvalidateDrawOrder()

    class ExposeVisible(BoolMeasurement):
        @override
        def GetName(self) -> str | None:
            return "visible"

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            # TODO: Implement
            return super().GetInt(owner)

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            # TODO: Implement
            return super().SetInt(value, owner)

    class ExposeClones(ReferenceSet):
        @override
        def GetName(self) -> str | None:
            return "clones"

        @override
        def GetBaseType(self) -> ScriptReference | None:
            return TFBType_ScriptSprite()

        @override
        def Deref(self, owner: ScriptReference, flag: int) -> ScriptReference | None:
            return cast("GameSprite", owner).m_clones

    class ExposePriority(IntMeasurement):
        @override
        def GetName(self) -> str | None:
            return "priority"

        @override
        def GetMax(self) -> int:
            return 0xFF

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            # TODO: Implement
            return super().GetInt(owner)

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            # TODO: Implement
            return super().SetInt(value, owner)

    class ExposePixelExtents(IntMeasurement):
        class EPE_ExposeX(IntMeasurement):
            @override
            def GetName(self) -> str | None:
                return "X"

            @override
            def GetMax(self) -> int:
                return 0

            @override
            def GetInt(self, owner: ScriptReference) -> int:
                if cast("GameSprite", owner).visible != 0:
                    return int(cast("GameSprite", owner).drawW)
                return 0

            @override
            def GetFloat(self, owner: ScriptReference) -> float:
                return float(to_s16(self.GetInt(owner)))


        class EPE_ExposeY(IntMeasurement):
            @override
            def GetName(self) -> str | None:
                return "Y"

            @override
            def GetMax(self) -> int:
                return 0

            @override
            def GetInt(self, owner: ScriptReference) -> int:
                if cast("GameSprite", owner).visible != 0:
                    return int(cast("GameSprite", owner).drawH)
                return 0

            @override
            def GetFloat(self, owner: ScriptReference) -> float:
                return float(to_s16(self.GetInt(owner)))

        @override
        def GetName(self) -> str | None:
            return "pixel extents"

        @override
        def GetKind(self) -> int:
            return 0

        @override
        def GetExposesOverride(self) -> list[type["ScriptReference"]]:
            return [
                ScriptSprite.ExposePixelExtents.EPE_ExposeX,
                ScriptSprite.ExposePixelExtents.EPE_ExposeY,
            ]

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            if cast("GameSprite", owner).visible == 0:
                return 0

            w = int(cast("GameSprite", owner).drawW) & 0xFFFF
            h = int(cast("GameSprite", owner).drawH) & 0xFFFF
            return to_s32((h << 16) | w)

    # endregion

    @override
    def GetName(self) -> str | None:
        return "sprite"

    @override
    def GetType(self) -> ScriptReference | None:
        return TFBType_ScriptSprite()

    @override
    def GetBaseType(self) -> ScriptReference | None:
        return TFBType_Placement

    @override
    def GetExposesOverride(self) -> list[type["ScriptReference"]]:
        return [
            ScriptSprite.ExposeData,
            ScriptSprite.ExposeLocation,
            ScriptSprite.ExposeScales,
            ScriptSprite.ExposeRotation,
            ScriptSprite.ExposeTint,
            ScriptSprite.ExposeJustification,
            ScriptSprite.ExposeVisible,
            ScriptSprite.ExposeClones,
            ScriptSprite.ExposePriority,
            ScriptSprite.ExposePixelExtents,
        ]

    @override
    def ResetStatics(self):
        Sprite_RemoveFromSpawnersAndClear(TFBType_SpriteShield_ExposeActiveSet())
        Sprite_RemoveFromSpawnersAndClear(TFBType_SpriteShield_ExposeRemovedSet())

    @override
    def GetVector(self, owner: ScriptReference) -> RwV3d:
        return cast("GameSprite", owner).location

    # --- end override


class _SpriteShield:
    class ExposeActiveSet(ReferenceSet):
        @override
        def GetName(self) -> str | None:
            return "active"

        @override
        def GetBaseType(self) -> ScriptReference | None:
            return TFBType_ScriptSprite()

    class ExposeRemovedSet(ReferenceSet):
        @override
        def GetName(self) -> str | None:
            return "removed"

        @override
        def GetBaseType(self) -> ScriptReference | None:
            return TFBType_ScriptSprite()

    def Destroy(self):
        TFBType_ScriptSprite().ResetStatics()


_spriteType: ScriptSprite | None = None


def TFBType_ScriptSprite() -> ScriptSprite:
    global _spriteType
    if _spriteType is None:
        shield = _SpriteShield()
        _spriteType = ScriptSprite()
        shield.Destroy()
    return _spriteType


_spriteShieldActiveSetProto: _SpriteShield.ExposeActiveSet | None = None


def TFBType_SpriteShield_ExposeActiveSet() -> _SpriteShield.ExposeActiveSet:
    global _spriteShieldActiveSetProto
    if _spriteShieldActiveSetProto is None:
        _spriteShieldActiveSetProto = _SpriteShield.ExposeActiveSet()
        _spriteShieldActiveSetProto.ResolveOrDeclareSymbol(
            TFBType_ScriptSprite(), None, TFBType_ScriptSprite()
        )
    return _spriteShieldActiveSetProto


_spriteShieldRemovedSetProto: _SpriteShield.ExposeRemovedSet | None = None


def TFBType_SpriteShield_ExposeRemovedSet() -> _SpriteShield.ExposeRemovedSet:
    global _spriteShieldRemovedSetProto
    if _spriteShieldRemovedSetProto is None:
        _spriteShieldRemovedSetProto = _SpriteShield.ExposeRemovedSet()
        _spriteShieldRemovedSetProto.ResolveOrDeclareSymbol(
            TFBType_ScriptSprite(), None, TFBType_ScriptSprite()
        )
    return _spriteShieldRemovedSetProto


# endregion
