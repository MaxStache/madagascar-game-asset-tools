"""Make madformats importable on the Python Blender ships.

madformats targets Python 3.12+, Blender 4.2 LTS ships 3.11. The only
3.12 feature on the BSP/TXD code path is ``typing.override``, a no-op
decorator at runtime.
"""

import typing

if not hasattr(typing, "override"):

    def _override(func):
        return func

    typing.override = _override  # type: ignore[attr-defined]
