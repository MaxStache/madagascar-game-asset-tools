from dataclasses import dataclass, field
from typing import BinaryIO

from madformats.lib.parser import Parser
from madformats.lib.rw.math import RwV3d, RW_Matrix3x3
from madformats.lib.writer import write_s32, write_u32


@dataclass
class RW_Triangle:
    vertex1: int = 0  # uint16
    vertex2: int = 0  # uint16
    vertex3: int = 0  # uint16
    materialIndex: int = 0  # uint16


@dataclass
class RW_GeometryTriangle:
    vertex2: int = 0  # uint16
    vertex1: int = 0  # uint16
    materialIndex: int = 0  # uint16
    vertex3: int = 0  # uint16


@dataclass
class RW_Frame:
    """https://gtamods.com/wiki/Frame_List_(RW_Section)"""

    rotation_matrix: RW_Matrix3x3 = field(default_factory=RW_Matrix3x3)
    position: RwV3d = field(default_factory=RwV3d)
    parent_idx: int = -1  # s32
    matrix_flags: int = 0  # u32 - see https://gtamods.com/wiki/Talk:Frame_List_(RW_Section)#Flags_under_Frame_Data

    @staticmethod
    def read(parser: Parser) -> "RW_Frame":
        frame = RW_Frame()
        frame.rotation_matrix = RW_Matrix3x3.read(parser)
        frame.position = RwV3d.read(parser)
        frame.parent_idx = parser.readInt32()
        frame.matrix_flags = parser.readUint32()

        return frame

    def write(self, f: BinaryIO):
        self.rotation_matrix.write(f)
        self.position.write(f)
        write_s32(f, self.parent_idx)
        write_u32(f, self.matrix_flags)
