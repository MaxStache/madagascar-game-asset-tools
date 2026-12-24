from typing import TYPE_CHECKING

from madformats.lib.rw_basics import RwMatrix, RwV3d

from ..util import Ref

if TYPE_CHECKING:
    from .gameactor import GameActor

class Collider:
    m_owner: "GameActor" # +0x00 
    m_min: RwV3d # +0x04
    m_minLink: Ref # +0x10
    m_max: RwV3d # +0x14 
    m_maxLink: Ref # +0x20
    m_unk24: RwV3d # +0x24
    m_halfExtents: RwV3d # +0x30
    m_unk3C: int # +0x3C
    m_offset: RwMatrix # +0x40
    m_extents: RwV3d # +0x80
    m_unk8C: int # +0x8C
    m_world: RwMatrix # +0x90
    m_velocity: RwV3d # +0xD0
    m_unkDC: float # +0xDC
    m_unkE0: int # +0xE0 
    m_unkE4: Ref # +0xE4
    m_padE8: int#  +0xE8
    m_padE8_2: int
