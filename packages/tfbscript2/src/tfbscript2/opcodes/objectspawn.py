import copy
from typing import override

from ..valuetypes.placement import TFBType_Placement
from ..valuetypes.anglemeasurement import TFBType_AngleMeasurement
from ..valuetypes.positionmeasurement import TFBType_PositionMeasurement

from ..valuetypes.scriptactor import TFBType_ScriptActor

from .. import globals as gs
from ..constants import COL_KEYWORD, BlockKind
from ..file_structs import FileScriptRef, FileScriptValue
from ..referencereader import ParamDesc, ScriptModeParam, ValueParam
from ..util import Ref, require
from .opcode import OpCode
from .objectcontrol import ObjectControl


class ObjectSpawn(ObjectControl):
    position: FileScriptRef | None = None
    facing: FileScriptValue | None = None
    # --- end values

    def __init__(
        self,
        flags: int = 0,
        target: FileScriptRef | None = None,
        mode: int = 0,
        position: FileScriptRef | None = None,
        facing: FileScriptValue | None = None,
    ):
        super().__init__(flags)
        self.target = target
        self.mode = mode
        self.position = position
        self.facing = facing if facing is not None else FileScriptValue()

    @override
    def GetName(self) -> str | None:
        return "spawn"

    @override
    def GetTypeName(self) -> str | None:
        return "spawn actor"

    @override
    def BlockType(self) -> int:
        return BlockKind.BLOCK_SELF

    @override
    def Parse(self) -> int:
        ParamDesc.Text(require(self.GetName()), COL_KEYWORD, None)

        ParamDesc.Reference(Ref(self, "target"), TFBType_Placement)

        ParamDesc.Text("at", 0xFFFFFF)

        ParamDesc.Reference(Ref(self, "position"), TFBType_PositionMeasurement)

        ParamDesc.Text("facing", 0xFFFFFF)

        ValueParam.ValueParam(Ref(self, "facing"), TFBType_AngleMeasurement, "", 2)

        if require(gs.TFB_PARSED_REF_TYPE).GetType() == TFBType_ScriptActor():
            ScriptModeParam.ScriptModeParam(Ref(self, "mode"))
        else:
            self.mode = 0

        return 0x20

    @override
    def Clone(self) -> OpCode | None:
        op = ObjectSpawn(
            flags=self.flags,
            target=self.target,
            mode=self.mode,
            position=self.position,
            facing=copy.deepcopy(self.facing),
        )
        gs.TFB_SCRIPT_ARENA.append(op)
        return op

    # --- end override


TFBType_ObjectSpawn = ObjectSpawn()
