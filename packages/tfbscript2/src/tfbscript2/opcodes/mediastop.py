from typing import override

from ..constants import COL_KEYWORD

from ..util import Ref, require

from ..file_structs import FileScriptRef

from ..referencereader import ParamDesc

from .. import globals as gs
from .opcode import OpCode

from ..valuetypes.scriptmedia import TFBType_Media


class MediaStop(OpCode):
    media: FileScriptRef
    # --- end values

    def __init__(self, flags: int = 0):
        super().__init__(flags)

    @override
    def GetName(self) -> str | None:
        return "stop media"

    @override
    def GetTypeName(self) -> str | None:
        return "stop sound"

    @override
    def Parse(self) -> int:
        ParamDesc.Text(require(self.GetName()), COL_KEYWORD, None)

        ParamDesc.Reference(Ref(self, "media"), TFBType_Media)
        
        return 0xC

    @override
    def Execute(self) -> int:
        # Not implemented because library doesnt implement runtime
        return super().Execute()

    @override
    def Clone(self) -> OpCode | None:
        op = MediaStop(
            flags=self.flags,
        )
        gs.TFB_SCRIPT_ARENA.append(op)
        return op

    # --- end override


TFBType_MediaStop = MediaStop()
