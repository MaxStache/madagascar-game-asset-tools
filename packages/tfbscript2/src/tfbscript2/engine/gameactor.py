from madformats.lib.rw_basics import RWColor32, RwMatrix, RwV3d
from tfbscript2.util import Ref

from ..opcontext import OpContext

from ..valuetypes.scriptactor import ScriptActor
from .collider import Collider


class GameActor(ScriptActor, Collider):
    m_pad98: int  # +0x098
    m_pad9C: int  # +0x09C
    m_transform: RwMatrix  # +0x190

    # parameter block
    m_paramVersion: int  # +0x1D0
    m_flags: int  # +0x1D4
    m_activationRange: float  # +0x1D8
    m_deactivationRange: float  # +0x1DC
    m_coneColor: RWColor32  # +0x1E0
    m_unk1E4: int  # +0x1E4
    m_blipColor: RWColor32  # +0x1E8
    m_fadePercent: int  # +0x1EC
    m_unk1F0: int  # +0x1F0
    m_unk1F4: int  # +0x1F4
    m_unk1F8: int  # +0x1F8
    m_unk1FC: int  # +0x1FC
    m_unk200: int  # +0x200
    m_unk204: int  # +0x204
    m_unk208: int  # +0x208
    m_unk20C: int  # +0x20C
    m_recordVersion: int  # +0x210
    m_coastFrames: int  # +0x214
    m_jumpDelay: int  # +0x218
    m_hitPoints: int  # +0x21C
    m_moveType: int  # +0x220
    m_groundSpeed: float  # +0x224
    m_groundTurnRate: float  # +0x228
    m_coneAngle: float  # +0x22C
    m_coneLength: float  # +0x230
    m_sweepAngle: float  # +0x234
    m_unk238: float  # +0x238
    m_initialJumpVelocity: float  # +0x23C
    m_upSpeed: float  # +0x240
    m_upAccel: float  # +0x244
    m_downAccel: float  # +0x248
    m_downSpeed: float  # +0x24C
    m_bounceRestitution: float  # +0x250
    m_weight: float  # +0x254
    m_groundAccel: float  # +0x258
    m_groundDecel: float  # +0x25C
    m_airSpeed: float  # +0x260
    m_airAccel: float  # +0x264
    m_airDecel: float  # +0x268
    m_zExtent: float  # +0x26C
    m_xExtent: float  # +0x270
    m_yExtent: float  # +0x274
    m_xOffset: float  # +0x278
    m_yOffset: float  # +0x27C
    m_zOffset: float  # +0x280
    m_airTurnRate: float  # +0x284
    m_slowestToSlowSpeed: float  # +0x288
    m_slowToFastSpeed: float  # +0x28C
    m_slowestRateMin: int  # +0x290
    m_slowestRateMax: int  # +0x294
    m_slowRateMin: int  # +0x298
    m_slowRateMax: int  # +0x29C
    m_fastRateMin: int  # +0x2A0
    m_fastRateMax: int  # +0x2A4
    m_id: int  # +0x2A8
    m_unk2AC: int  # +0x2AC
    m_unk2B0: int  # +0x2B0
    m_unk2B4: int  # +0x2B4
    m_unk2B8: int  # +0x2B8
    m_unk2BC: int  # +0x2BC
    m_unk2C0: float  # +0x2C0
    m_unk2C4: float  # +0x2C4
    m_unk2C8: float  # +0x2C8
    m_unk2CC: int  # +0x2CC
    m_unk2D0: int  # +0x2D0
    m_unk2D4: int  # +0x2D4
    m_unk2D8: int  # +0x2D8
    m_unk2DC: int  # +0x2DC
    m_unk2E0: int  # +0x2E0

    # runtime
    m_refCount: int  # +0x2E4
    # m_prototype: CProtoActor  # +0x2E8 TODO: ADD CProtoActor, then uncommment
    m_modelInstance: Ref | None  # +0x2EC
    m_spawner: "GameActor"  # +0x2F0
    m_suspendScript: int  # +0x2F4
    m_teleportTime: int  # +0x2F8
    m_moveStartTime: int  # +0x2FC
    m_moveDurationMs: int  # +0x300
    m_moveStart: RwV3d  # +0x304
    m_tintColor: RWColor32  # +0x310
    m_script: OpContext  # +0x314
    m_facing: float  # +0x330
    m_facingDelta: float  # +0x334
    m_tilt: float  # +0x338
    m_roll: float  # +0x33C
    m_targetFacing: float  # +0x340
    m_startFacing: float  # +0x344
    m_origin: RwV3d  # +0x348
    m_destination: RwV3d  # +0x354
