import io
from dataclasses import dataclass, field
from enum import IntEnum
from typing import BinaryIO, override

from madformats.lib.parser import Parser
from madformats.lib.rw.chunk import RWHeader, expect_chunk_type_or_raise
from madformats.lib.rw.math import RwV3d
from madformats.lib.rw.section import RW_Section
from madformats.lib.rwConstants import RWSectionType
from madformats.lib.writer import write_f16, write_f32, write_u32

KEYFRAME_PARENT_NONE_OFFSET = 0xFF30C9D8


class RW_AnimAnimation_KeyframeType(IntEnum):
    # RW common
    UNCOMPRESSED = 0x1
    COMPRESSED = 0x2
    # Other studios may have additional keyframe types


@dataclass
class RW_AnimAnimation_CompressedKeyframe:
    time: float = field(default=0.0)  # in seconds

    rotation: tuple[float, float, float, float] = field(
        default_factory=lambda: (0.0, 0.0, 0.0, 1.0),
    )  # Quantized quaternion components

    position: tuple[float, float, float] = field(
        default_factory=lambda: (0.0, 0.0, 0.0),
    )  # Quantized position components

    prev_frame_off: int = field(default=0)  # Offset to the previous keyframe

    bone_id: int = field(default=-1)  # Bone ID

    @classmethod
    def read(cls, parser: Parser) -> "RW_AnimAnimation_CompressedKeyframe":
        kf = cls()

        kf.time = parser.readFloat()  # in seconds

        # print(kf.time)

        kf.rotation = (  # Quantized quaternion components.Quantized quaternion components.
            parser.readFloat16(),  # x
            parser.readFloat16(),  # y
            parser.readFloat16(),  # z
            parser.readFloat16(),  # w
        )

        kf.position = (  # Quantized position components.
            parser.readFloat16(),  # x
            parser.readFloat16(),  # y
            parser.readFloat16(),  # z
        )

        kf.prev_frame_off = parser.readUint32()  # Offset to the previous keyframe

        return kf

    def write(self, f: BinaryIO, idx: int, prev_keyframe_offsets: dict[int, int]):
        write_f32(f, self.time)

        write_f16(f, self.rotation[0])
        write_f16(f, self.rotation[1])
        write_f16(f, self.rotation[2])
        write_f16(f, self.rotation[3])

        write_f16(f, self.position[0])
        write_f16(f, self.position[1])
        write_f16(f, self.position[2])

        if self.bone_id in prev_keyframe_offsets:
            write_u32(f, KEYFRAME_PARENT_NONE_OFFSET)
        else:
            write_u32(f, prev_keyframe_offsets[self.bone_id])
        prev_keyframe_offsets[self.bone_id] = idx * 22


@dataclass
class RW_AnimAnimation(RW_Section):
    header: RWHeader = field(default_factory=RWHeader)

    version: int = field(default=0x100)  # 0x100 = version 1.0 etc.
    keyframe_type: RW_AnimAnimation_KeyframeType = field(
        default=RW_AnimAnimation_KeyframeType.UNCOMPRESSED,
    )

    keyframe_count: int = field(default=0)

    flags: int = field(default=0)  # unknown flags

    duration: float = field(default=0.0)  # duration in seconds

    keyframes: list[RW_AnimAnimation_CompressedKeyframe] = field(
        default_factory=list,
    )

    pos_offset: RwV3d = field(default_factory=RwV3d)
    pos_scale: RwV3d = field(default_factory=RwV3d)

    @classmethod
    @override
    def read(
        cls, parser: Parser, parent: RW_Section | None = None
    ) -> "RW_AnimAnimation":
        anim = cls()
        anim.header = RWHeader.read(parser)
        expect_chunk_type_or_raise(
            anim.header,
            RWSectionType.rwID_ANIMANIMATION.value,
            "RW_AnimAnimation chunk type",
        )

        anim.version = parser.readUint32()
        anim.keyframe_type = RW_AnimAnimation_KeyframeType(parser.readUint32())

        anim.keyframe_count = parser.readUint32()
        anim.flags = parser.readUint32()

        anim.duration = parser.readFloat()

        if anim.keyframe_type == RW_AnimAnimation_KeyframeType.UNCOMPRESSED:
            raise NotImplementedError("Uncompressed keyframes are not implemented yet.")
        if anim.keyframe_type == RW_AnimAnimation_KeyframeType.COMPRESSED:
            anim._read_keyframes_compressed(parser)
        else:
            raise ValueError(f"Unhandled keyframe type: {anim.keyframe_type}")

        return anim

    def _read_keyframes_compressed(self, parser: Parser):
        KEYFRAME_SIZE = 22  # Each compressed keyframe is 22 bytes
        keyframe_offsets: list[int] = []
        bone_id = -1

        for idx in range(self.keyframe_count):
            keyframe_offsets.append(idx * 24)  # using 24 bytes for a keyframe, whyever
            keyframe_parser = Parser(parser.readBytes(KEYFRAME_SIZE))

            keyframe = RW_AnimAnimation_CompressedKeyframe.read(
                keyframe_parser,
            )

            if keyframe.prev_frame_off & 0x3F000000:
                bone_id = bone_id + 1 if keyframe.time == 0.0 else 0
            else:
                prev_kf_id = keyframe_offsets.index(keyframe.prev_frame_off)
                bone_id = self.keyframes[prev_kf_id].bone_id

            keyframe.bone_id = bone_id

            self.keyframes.append(keyframe)

        self.pos_offset = RwV3d.read(parser)
        self.pos_scale = RwV3d.read(parser)

    @override
    def write(self, f, stamp, parent: RW_Section | None = None):
        buf = io.BytesIO()

        prev_keyframe_offsets: dict[int, int] = {}
        for kf_idx, kf in enumerate(self.keyframes):
            kf.write(buf, kf_idx, prev_keyframe_offsets)

        rw_header = RWHeader(
            type=RWSectionType.rwID_ANIMANIMATION.value,
            size=len(buf.getvalue()),
            library_id_stamp=stamp,
        )
        f.write(rw_header.pack())
        f.write(buf.getvalue())
