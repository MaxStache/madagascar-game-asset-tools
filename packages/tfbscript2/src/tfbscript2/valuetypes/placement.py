from typing import override

from ..util import require

from ..valuetypes.referenceset import ReferenceSet

from ..scriptreference import ScriptReference
from .positionmeasurement import PositionMeasurement, TFBType_PositionMeasurement

from madformats.lib.rw_basics import RwV3d


class Placement(PositionMeasurement):
    m_unk04: int
    m_outbox: ReferenceSet
    m_clones: "PlacementSet"
    m_self: "Placement"
    m_unk3C: int
    # --end values

    @override
    def GetName(self) -> str | None:
        return "position"

    @override
    def GetType(self) -> ScriptReference | None:
        return TFBType_Placement

    @override
    def GetBaseType(self) -> ScriptReference | None:
        return TFBType_PositionMeasurement

    # --- end override

    def Remove(self) -> None:
        return

    def Reset(self) -> None:
        return

    def Control(self, activate: bool) -> bool:
        return True

    def Spawn(self, pos: RwV3d, activate: bool) -> "Placement | None":
        return None

    def GetSpawner(self) -> "Placement | None":
        return None

    def IsSolidCollider(self) -> bool:
        return False

    def IsMeshCollider(self) -> bool:
        return False

    def IsMeshCollidee(self) -> bool:
        return False

    def PlayAnimation(self, animIdx: int) -> int:
        return 0

    def GetOrSetAnimMapping(self, slot: int, animIdx: int) -> int:
        return 0

    def SetDestination(self, dest: RwV3d, stop: bool) -> None:
        return

    def SetDestinationTimed(self, dest: RwV3d, seconds: float) -> None:
        return

    def SetAttachTarget(self, target: "Placement") -> None:
        return

    # --- end virtual


TFBType_Placement = Placement()


class PlacementSet(ReferenceSet):
    m_owner: Placement | None
    m_unk1C: int

    def __init__(self, sorted: bool = True, owner: Placement | None = None):
        super().__init__(sorted)

        self.m_owner = owner
        self.m_unk1C = 0

    @override
    def GetBaseType(self) -> ScriptReference | None:
        return require(self.m_owner).GetType()
