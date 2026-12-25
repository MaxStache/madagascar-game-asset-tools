"""TFB material extension (0x800000F6).

Reverse-engineered from the PC Game.exe stream read callback FUN_0045f7d0,
which dispatches on the leading version word. Versions 0x0F0F000A..0x0F0F000D
are cumulative:

    0x0A  FUN_0045e8d0  flags, blendMode, alphaTestRef, alphaTestFunc,
                        [8 x f32 UV animation if flags & 0x2]
    0x0B  FUN_0045e9e0  + u32 numTexSets, numTexSets x TFBTexSet
    0x0C  FUN_0045eaf0  + u32 colourCurveCount, [TFBCurve if > 0]
                        + u32 alphaCurveCount,  [TFBCurve if > 0]
    0x0D  FUN_0045ebf0  + u8 (stored at material plugin offset 0x2D8)

Older layouts (< 0x0A) are kept as raw bytes. Any bytes after the parsed
payload are kept in ``trailing`` so writing is always byte-identical.
"""

import io
from dataclasses import dataclass, field
from typing import BinaryIO, override

from madformats.lib.parser import Parser
from madformats.lib.rw_basics import RW_Section, RWHeader, expect_chunk_type_or_raise
from madformats.lib.writer import write_f32, write_u8, write_u32
from madformats.sections.TFB.tfbshared import TFBCurve, TFBTexSet

CHUNK_ID = 0x800000F6

_V_BASE = 0x0F0F000A
_V_TEXSETS = 0x0F0F000B
_V_CURVES = 0x0F0F000C
_V_U8 = 0x0F0F000D


@dataclass
class RpTFBUVAnimation:
    """Moving texture, applied when flags 0x1 and 0x2 are both set.

    Game.exe FUN_0045e4f0, with t in seconds and frequency in radians per second:
        u = fract(t * uScrollRate + sin(t * uFrequency + uPhase) * uAmplitude)
        v likewise; (u, -v) is then added to the texture coordinates.
    """

    uScrollRate: float = field(default=0.0)
    vScrollRate: float = field(default=0.0)

    uAmplitude: float = field(default=0.0)
    vAmplitude: float = field(default=0.0)

    uFrequency: float = field(default=0.0)
    vFrequency: float = field(default=0.0)

    uPhase: float = field(default=0.0)
    vPhase: float = field(default=0.0)

    FIELDS = (
        "uScrollRate",
        "vScrollRate",
        "uAmplitude",
        "vAmplitude",
        "uFrequency",
        "vFrequency",
        "uPhase",
        "vPhase",
    )

    @classmethod
    def read(cls, parser: Parser) -> "RpTFBUVAnimation":
        anim = cls()
        for name in cls.FIELDS:
            setattr(anim, name, parser.readFloat())
        return anim

    def write(self, f: BinaryIO) -> None:
        for name in self.FIELDS:
            write_f32(f, getattr(self, name))


@dataclass
class RpTFBMaterialFlags:
    """View over the raw flag word. ``raw`` is the source of truth."""

    raw: int = 0

    ENABLE_ANIMATION = 0x0001  # per-frame animation (UV / flipbook / curves)
    UV_TRANSFORM = 0x0002  # eight UV floats are present
    UNKNOWN_0008 = 0x0008
    UNKNOWN_0200 = 0x0200
    STENCIL_WRITE = 0x0400  # writes material pixels into the stencil buffer

    @staticmethod
    def decode(value: int) -> "RpTFBMaterialFlags":
        return RpTFBMaterialFlags(raw=value & 0xFFFFFFFF)

    def encode(self) -> int:
        return self.raw & 0xFFFFFFFF

    def _get(self, bit: int) -> bool:
        return bool(self.raw & bit)

    def _set(self, bit: int, on: bool) -> None:
        self.raw = (self.raw | bit) if on else (self.raw & ~bit)

    @property
    def enableAnimation(self) -> bool:
        return self._get(self.ENABLE_ANIMATION)

    @enableAnimation.setter
    def enableAnimation(self, on: bool) -> None:
        self._set(self.ENABLE_ANIMATION, on)

    @property
    def uvTransform(self) -> bool:
        return self._get(self.UV_TRANSFORM)

    @uvTransform.setter
    def uvTransform(self, on: bool) -> None:
        self._set(self.UV_TRANSFORM, on)

    @property
    def stencilWrite(self) -> bool:
        return self._get(self.STENCIL_WRITE)

    @stencilWrite.setter
    def stencilWrite(self, on: bool) -> None:
        self._set(self.STENCIL_WRITE, on)


@dataclass
class RW_TFB_TFBMaterial(RW_Section):
    header: RWHeader = field(default_factory=RWHeader)

    version: int = field(default=_V_U8)

    flags: RpTFBMaterialFlags = field(default_factory=RpTFBMaterialFlags)

    blendMode: int = field(default=3)
    alphaTestRef: int = field(default=2)
    alphaTestFunc: int = field(default=5)

    uvAnim: RpTFBUVAnimation = field(default_factory=RpTFBUVAnimation)

    texSets: list[TFBTexSet] = field(default_factory=list)

    # The game only checks "> 0" and then reads exactly one curve.
    colourCurveCount: int = field(default=0)
    colourCurve: TFBCurve | None = field(default=None)
    alphaCurveCount: int = field(default=0)
    alphaCurve: TFBCurve | None = field(default=None)

    unknown_2D8: int = field(default=0)  # u8, seen: 0, 1, 2, 3

    # Payload of an unsupported version, or bytes left after parsing.
    raw_payload: bytes | None = field(default=None, repr=False)
    trailing: bytes = field(default=b"", repr=False)

    @property
    def is_typed(self) -> bool:
        return self.raw_payload is None

    @classmethod
    @override
    def read(
        cls,
        parser: Parser,
        parent: RW_Section | None = None,
    ) -> "RW_TFB_TFBMaterial":
        tfbmat = cls()
        tfbmat.header = RWHeader.read(parser)
        expect_chunk_type_or_raise(
            tfbmat.header,
            CHUNK_ID,
            "RW_TFB_TFBMaterial chunk type",
        )
        payload = parser.readBytes(tfbmat.header.size)
        p = Parser(payload)

        tfbmat.version = p.readUint32()
        if not (_V_BASE <= tfbmat.version <= _V_U8):
            tfbmat.raw_payload = payload
            return tfbmat

        tfbmat.flags = RpTFBMaterialFlags.decode(p.readUint32())
        tfbmat.blendMode = p.readUint32()
        tfbmat.alphaTestRef = p.readUint32()
        tfbmat.alphaTestFunc = p.readUint32()
        if tfbmat.flags.uvTransform:
            tfbmat.uvAnim = RpTFBUVAnimation.read(p)

        if tfbmat.version >= _V_TEXSETS:
            count = p.readInt32()
            tfbmat.texSets = [TFBTexSet.read(p) for _ in range(max(count, 0))]

        if tfbmat.version >= _V_CURVES:
            tfbmat.colourCurveCount = p.readInt32()
            if tfbmat.colourCurveCount > 0:
                tfbmat.colourCurve = TFBCurve.read(p)
            tfbmat.alphaCurveCount = p.readInt32()
            if tfbmat.alphaCurveCount > 0:
                tfbmat.alphaCurve = TFBCurve.read(p)

        if tfbmat.version >= _V_U8:
            tfbmat.unknown_2D8 = p.readUint8()

        tfbmat.trailing = p.readRemaining()
        return tfbmat

    def pack_payload(self, stamp: int) -> bytes:
        if self.raw_payload is not None:
            return self.raw_payload

        buf = io.BytesIO()
        write_u32(buf, self.version)
        write_u32(buf, self.flags.encode())
        write_u32(buf, self.blendMode)
        write_u32(buf, self.alphaTestRef)
        write_u32(buf, self.alphaTestFunc)
        if self.flags.uvTransform:
            self.uvAnim.write(buf)

        if self.version >= _V_TEXSETS:
            write_u32(buf, len(self.texSets))
            for ts in self.texSets:
                ts.write(buf, stamp)

        if self.version >= _V_CURVES:
            for count, curve, what in (
                (self.colourCurveCount, self.colourCurve, "colour"),
                (self.alphaCurveCount, self.alphaCurve, "alpha"),
            ):
                write_u32(buf, count & 0xFFFFFFFF)
                if count > 0:
                    if curve is None:
                        raise ValueError(f"{what}CurveCount > 0 but no {what} curve")
                    curve.write(buf)

        if self.version >= _V_U8:
            write_u8(buf, self.unknown_2D8)

        buf.write(self.trailing)
        return buf.getvalue()

    @override
    def write(self, f: BinaryIO, stamp: int, parent: RW_Section | None = None):
        payload = self.pack_payload(stamp)
        rw_header = RWHeader(
            type=CHUNK_ID,
            size=len(payload),
            library_id_stamp=stamp,
        )
        f.write(rw_header.pack())
        f.write(payload)
