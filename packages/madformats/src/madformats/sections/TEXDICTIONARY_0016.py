import io
import os
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import BinaryIO, override

from madformats.lib.parser import Parser
from madformats.lib.rw_basics import (
    RW_Section,
    RWHeader,
    expect_chunk_type_or_raise,
    library_id_unpack,
)
from madformats.lib.rwConstants import RWSectionType
from madformats.lib.writer import write_u16, write_u32
from madformats.sections.EXTENSION_0003 import RW_Extension
from madformats.sections.TEXTURENATIVE_0015 import RW_TextureNative, create_texture

# textureCount is a u16 from RW 3.6 on, which every Madagascar dictionary is.
MAX_TEXTURES_PER_DICTIONARY = 0xFFFF


class RW_TextureDictionary_DeviceId(Enum):
    D3D8 = 1
    D3D9 = 2
    PS2 = 6
    XBOX = 8
    PS3 = 10


@dataclass
class RW_TextureDictionary_Struct(RW_Section):
    """https://gtamods.com/wiki/Texture_Dictionary_(RW_Section)"""

    header: RWHeader = field(default_factory=RWHeader)

    # if version > 0x3600
    textureCount: int = 0  # u16 - determines count of Raster sections

    deviceId: RW_TextureDictionary_DeviceId = RW_TextureDictionary_DeviceId.D3D8
    # else
    # textureCount: int = 0 # u32 - determines count of Raster sections
    # endif

    @classmethod
    @override
    def read(
        cls, parser: Parser, parent: RW_Section | None = None
    ) -> "RW_TextureDictionary_Struct":
        texdict_s = cls()
        texdict_s.header = RWHeader.read(parser)
        expect_chunk_type_or_raise(
            texdict_s.header,
            RWSectionType.rwID_STRUCT.value,
            "RW_TextureDictionary_Struct chunk type",
        )

        if texdict_s.header.version > 0x3600:
            texdict_s.textureCount = parser.readUint16()
            texdict_s.deviceId = RW_TextureDictionary_DeviceId(parser.readUint16())
        else:
            texdict_s.textureCount = parser.readUint32()

        return texdict_s

    @override
    def write(self, f: BinaryIO, stamp: int, parent: RW_Section | None = None):
        buf = io.BytesIO()

        # Count the parent's actual textures so a stale textureCount can't desync the file
        if isinstance(parent, RW_TextureDictionary):
            texture_count = len(parent.textures)
        else:
            texture_count = self.textureCount

        if library_id_unpack(stamp)[0] > 0x3600:
            write_u16(buf, texture_count)
            write_u16(buf, self.deviceId.value)
        else:
            write_u32(buf, texture_count)

        rw_header = RWHeader(
            type=RWSectionType.rwID_STRUCT.value,
            size=len(buf.getvalue()),
            library_id_stamp=stamp,
        )
        f.write(rw_header.pack())
        f.write(buf.getvalue())


@dataclass
class RW_TextureDictionary(RW_Section):
    header: RWHeader = field(default_factory=RWHeader)

    struct: RW_TextureDictionary_Struct = field(
        default_factory=RW_TextureDictionary_Struct
    )

    textures: list[RW_TextureNative] = field(default_factory=list)

    extension: RW_Extension = field(default_factory=RW_Extension)

    @classmethod
    @override
    def read(
        cls, parser: Parser, parent: RW_Section | None = None
    ) -> "RW_TextureDictionary":
        texdict = cls()
        texdict.header = RWHeader.read(parser)
        expect_chunk_type_or_raise(
            texdict.header,
            RWSectionType.rwID_TEXDICTIONARY.value,
            "RW_TextureDictionary chunk type",
        )

        texdict.struct = RW_TextureDictionary_Struct.read(parser, parent=texdict)

        for _ in range(texdict.struct.textureCount):
            tex = RW_TextureNative.read(parser, parent=texdict)
            texdict.textures.append(tex)

        texdict.extension = RW_Extension.read(parser, parent=texdict)

        return texdict

    @override
    def write(self, f, stamp, parent: RW_Section | None = None):
        if isinstance(f, (str, os.PathLike)):
            with open(f, "wb") as out:
                self.write(out, stamp, parent=parent)
            return

        buf = io.BytesIO()

        self.struct.write(buf, stamp, parent=self)

        for tex in self.textures:
            tex.write(buf, stamp, parent=self)

        self.extension.write(buf, stamp, parent=self)

        rw_header = RWHeader(
            type=RWSectionType.rwID_TEXDICTIONARY.value,
            size=len(buf.getvalue()),
            library_id_stamp=stamp,
        )
        f.write(rw_header.pack())
        f.write(buf.getvalue())

    def export_all(
        self,
        output_dir: str | Path,
        raise_on_error: bool = True,
        all_mipmaps: bool = False,
    ):
        """Export all textures in a TXD to PNG files.

        Args:
            output_dir: Directory to write PNGs into (created if needed).
            raise_on_error: Abort on the first failed texture instead of
                reporting it and carrying on.
            all_mipmaps: Write every mipmap level side by side, largest first,
                instead of just the full resolution level.

        """
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        for i, tex in enumerate(self.textures):
            name = tex.struct.name or f"texture_{i}"
            out_path = output_dir / f"{name}.png"
            try:
                tex.export_png(out_path, all_mipmaps=all_mipmaps)
            except Exception as e:
                if raise_on_error:
                    raise RuntimeError(
                        f"Failed to export texture {name} to {out_path}: {e}"
                    ) from e
                print(f"  Failed to export {name}: {e}")

    def add_texture(self, texture: RW_TextureNative):
        """Add a texture to the dictionary an update textureCount"""
        if len(self.textures) >= MAX_TEXTURES_PER_DICTIONARY:
            raise ValueError(
                "A texture dictionary can hold at most "
                + f"{MAX_TEXTURES_PER_DICTIONARY} textures",
            )

        self.textures.append(texture)
        self.struct.textureCount = len(self.textures)

    def add_texture_from_image(self, name: str, filepath: Path | str):
        from PIL import Image  # not in Blender, which reads TXDs with this module

        image = Image.open(filepath).convert("RGBA")
        
        self.add_texture(
            create_texture(
                name=name,
                rgba=image.tobytes(),
                width=image.size[0],
                height=image.size[1],
            ),
        )


    def find_texture_by_name(self, name: str) -> RW_TextureNative | None:
        """Find a texture by name in the dictionary."""
        for tex in self.textures:
            if tex.struct.name == name:
                return tex
        return None
