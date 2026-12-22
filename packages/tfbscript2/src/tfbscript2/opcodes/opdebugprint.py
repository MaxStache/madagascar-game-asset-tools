from typing import override

from ..util import Ref, require

from ..valuetypes.userreference import TFBType_UserReference

from .. import globals as gs
from .opcode import OpCode, TFBType_OpCode

from ..file_structs import FileScriptRef

from ..referencereader import ParamDesc

s_printTargets = ["target", "host"]


class OpDebugPrint(OpCode):
    target: FileScriptRef
    text: str = ""
    # --- end values

    def __init__(self, flags: int = 0):
        super().__init__(flags)

    @override
    def GetName(self) -> str | None:
        return "print"

    @override
    def Parse(self) -> int:

        ParamDesc.Text(require(self.GetName()), 0x00C0FF)
        ParamDesc.Reference(Ref(self, "target"), TFBType_UserReference)
        ParamDesc.Text("to", 0xFFFFFF)
        ParamDesc.Dropdown(Ref(self, "flags"), s_printTargets, -1)
        ParamDesc.Text("with text", 0xFFFFFF)
        ParamDesc.Text(Ref(self, "text"), 0xFFFFFF, TFBType_OpCode())

        if gs.WRITE_VERBOSE_LOG:
            print(f"\t\t-> PRINT: {self.target} {self.text.replace('\n', '\n\t\t  ')}")

        return 0

    @override
    def Clone(self) -> OpCode | None:
        if gs.EXTENDED_OP_CLONING:
            op = OpDebugPrint(
                flags=self.flags,
            )
            gs.TFB_SCRIPT_ARENA.append(op)
            return op
        else:
            super().Clone()

    # --- end override


TFBType_OpDebugPrint = OpDebugPrint()
