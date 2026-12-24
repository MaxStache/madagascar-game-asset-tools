import copy
from typing import override

from ..valuetypes.anglemeasurement import TFBType_AngleMeasurement
from ..valuetypes.vectormeasurement import TFBType_VectorMeasurement

from .. import globals as gs
from ..constants import COL_KEYWORD
from ..file_structs import FileScriptRef, FileScriptValue

from ..referencereader import ParamDesc, ValueParam
from ..util import Ref, require
from .opcode import OpCode

s_displaceMode: list[str] = ["relative", "absolute"]


class ObjectDisplace(OpCode):
    target: FileScriptRef | None = None
    mode: int | None = None
    heading: FileScriptValue
    pitch: FileScriptValue
    length: FileScriptValue
    # --- end values

    def __init__(
        self,
        flags: int = 0,
        target: FileScriptRef | None = None,
        mode: int | None = None,
        heading: FileScriptValue | None = None,
        pitch: FileScriptValue | None = None,
        length: FileScriptValue | None = None,
    ):
        super().__init__(flags)
        self.target = target
        self.mode = mode
        self.heading = heading if heading is not None else FileScriptValue()
        self.pitch = pitch if pitch is not None else FileScriptValue()
        self.length = length if length is not None else FileScriptValue()

    @override
    def GetName(self) -> str | None:
        return "displace"

    @override
    def Parse(self) -> int:
        ParamDesc.Text(require(self.GetName()), COL_KEYWORD, None)

        ParamDesc.Reference(Ref(self, "target"), TFBType_VectorMeasurement)

        ParamDesc.Dropdown(Ref(self, "mode"), s_displaceMode, 0)

        ParamDesc.Text("HEADING:", 0xFFFFFF)
        ValueParam.ValueParam(Ref(self, "heading"), TFBType_AngleMeasurement, "", 2)

        ParamDesc.Text("PITCH:", 0xFFFFFF)
        ValueParam.ValueParam(Ref(self, "pitch"), TFBType_AngleMeasurement, "", 2)

        ParamDesc.Text("LENGTH:", 0xFFFFFF)
        ValueParam.ValueParam(Ref(self, "length"), require(gs.TFB_PARSED_REF_TYPE), "", 4)

        return 0x30

    @override
    def Clone(self) -> OpCode | None:
        op = ObjectDisplace(
            flags=self.flags,
            target=self.target,
            mode=self.mode,
            heading=copy.deepcopy(self.heading),
            pitch=copy.deepcopy(self.pitch),
            length=copy.deepcopy(self.length),
        )
        gs.TFB_SCRIPT_ARENA.append(op)
        return op

    # --- end override


TFBType_ObjectDisplace = ObjectDisplace()
