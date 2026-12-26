"""bsp.py — RenderWare World (.BSP) Library
========================================================

Read, write, (export, and import) Renderware BSP files.

"""

from pathlib import Path

from madformats.lib.parser import Parser
from madformats.sections import RW_World


def load_bsp(filepath: str | Path) -> RW_World:
    """Load a BSP file from disk

    Args:
        filepath: Path to the .bsp file.

    Returns:
        Parsed BSP.

    """
    with open(filepath, "rb") as f:
        parser = Parser(f.read(), endian="little")

    return RW_World.read(parser, parent=None)


def loads_bsp(data: bytes) -> RW_World:
    """Load a BSP from stream

    Args:
        bytestream: Bytes of the .bsp.

    Returns:
        Parsed RW_World.

    """
    parser = Parser(data, endian="little")

    return RW_World.read(parser, parent=None)

def dumps_bsp(world: RW_World, stamp: int | None = None) -> bytes:
    """Serialise a world. ``stamp`` defaults to the worlds stored own library stamp or the default one."""
    import io
    buf = io.BytesIO()
    world.write(buf, stamp if stamp is not None else world.header.library_id_stamp)
    return buf.getvalue()

def save_bsp(world: RW_World, filepath: str | Path, stamp: int | None = None) -> None:
    """Write a world to disk (see dumps_bsp)."""
    Path(filepath).write_bytes(dumps_bsp(world, stamp))