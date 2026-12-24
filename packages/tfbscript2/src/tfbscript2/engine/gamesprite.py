from typing import Literal

from madformats.lib.rw_basics import RWColor32, RwV3d
from tfbscript2.util import Ref

from ..valuetypes.scriptsprite import ScriptSprite
from ..valuetypes.placement import Placement
from ..constants import FLT_MAX_F32


class CSprite:
    flags: int  # +0x00  bit0 = size from attrs instead of texture, bit1 = text-fit axis
    texture: Ref  # +0x04
    font: Ref  # +0x08
    model: Ref  # +0x0C
    text: str  # +0x10
    unk14: int  # +0x14
    justification: int  # +0x18
    location: RwV3d  # +0x1C  {x, FLT_MAX, y}
    scaleX: float  # +0x28
    scaleY: float  # +0x2C
    rotation: float  # +0x30
    w: float  # +0x34
    h: float  # +0x38
    tint: RWColor32  # +0x3C
    roll: float  # +0x40
    tilt: float  # +0x44
    facing: float  # +0x48
    justifyX: float  # +0x4C
    justifyY: float  # +0x50

    # resolved every frame
    drawVisible: int  # +0x54
    drawX: float  # +0x58
    drawY: float  # +0x5C
    drawScaleX: float  # +0x60
    drawScaleY: float  # +0x64
    drawRotation: float  # +0x68
    drawAlpha: float  # +0x6C
    drawW: float  # +0x70
    drawH: float  # +0x74
    drawTint: RWColor32  # +0x78
    drawPriority: int  # +0x7C
    drawData: int  # +0x80
    distanceScale: float  # +0x84

    def __init__(self) -> None:
        self.location = RwV3d(x=320.0, y=FLT_MAX_F32, z=240.0)
        self.distanceScale = 1


DRAW_NOT_LINKED: Literal[-1] = -1  # drawNext value for a sprite not in the draw list


class GameSprite(ScriptSprite, CSprite):
    refCount: int  # +0xDC
    name: str  # +0xE0
    # object: SpriteObject        # +0xE4  ctor arg TODO:  add SpriteObject, thne uncomment
    spawner: Placement | None  # +0xE8
    scalePercent: list[float]  # +0xEC
    visible: int  # +0xF0
    linkedEntity: Ref | None  # +0xF4
    shrinkWithDistance: int  # +0xF8
    explicitW: float  # +0xFC
    explicitH: float  # +0x100
    sortKey: float  # +0x104
    parentName: str  # +0x108
    inheritMask: (
        int  # +0x10C  1 pos, 2 scale, 4 tint, 8 vis, 0x10 rot, 0x20 prio, 0x40 alpha
    )
    parentAnchor: int  # +0x110
    updateStamp: int  # +0x114
    drawNext: (
        "GameSprite | None | Literal[-1]"  # +0x118  DRAW_NOT_LINKED when not linked
    )
    parent: "GameSprite | None"  # +0x11C
    childCount: int  # +0x120

    def __init__(self) -> None:
        super().__init__()
        self.refCount = 0
        self.name = ""
        self.spawner = None
        self.visible = 1
        self.linkedEntity = None
        self.shrinkWithDistance = 1
        self.explicitW = 32.0
        self.explicitH = 32.0
        self.parentName = ""
        self.parentAnchor = 0
        self.updateStamp = -1
        self.drawNext = DRAW_NOT_LINKED
        self.parent = None
        self.childCount = 0

        self.scalePercent = [0,0]
