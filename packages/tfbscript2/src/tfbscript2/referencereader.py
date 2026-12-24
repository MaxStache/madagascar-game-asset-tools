from typing import TYPE_CHECKING, cast

from .scriptreference import ScriptReference
from .typecheck import TFBIsTypeOf

if TYPE_CHECKING:
    from .opcodes.variablefind import VariableFind

from enum import Enum

from . import globals as gs
from . import (
    typeregistry as _tr,
)  # module import: typeregistry -> opbehavior -> here is circular
from .constants import LOCAL_BASE, FLG_IsEditor, RefContstants
from .file_structs import (
    FileScriptRef,
    FileScriptValue,
    FileScriptValueTag,
)
from .nametable import NameEntry, SplitTypedName, TFBFindGlobalSymbol, TFBGetSymbol
from .util import Ref, require, stricmp
from .valuetypes.intmeasurement import TFBType_IntMeasurement
from .valuetypes.referenceset import TFBType_ReferenceSet
from .valuetypes.userreference import TFBType_UserReference
from .valuetypes.valueinterface import TFBType_ValueInterface


class ParamKind(Enum):
    PARAM_REFERENCE = 0
    PARAM_SET = 1
    PARAM_NUMBER = 3
    PARAM_DROPDOWN = 5
    PARAM_TEXT = 7


s_relOpNames = ["<=", "=", ">=", "<", ">", "<>"]
s_arithNames = ["+", "-", "*", "/"]
s_angleArithNames = ["+", "-"]


class ParamDesc:
    m_text: str
    m_index: int
    m_value: Ref | None  # +0x104 Maybe a value for Number type??? Uncomfirmed
    m_unknown104: int
    m_color: int
    m_kind: ParamKind

    # UNION m_extra
    m_choices: list[str]
    m_valueType: ScriptReference | None = None
    # end UNION

    m_link: Ref[int] | int
    m_target: Ref | None

    def __init__(self, allowThisInit: bool = False) -> None:
        """allowThisInit is a safety gate because i want people to init with my constructors"""
        if not allowThisInit:
            raise AssertionError(
                "Cannot init ParamDesc, use constructors: Reference, Text, Dropdown or Number instead"
            )

    @classmethod
    def Text(
        cls, text: Ref[str] | str, color: int, valueType: ScriptReference | None = None
    ) -> "ParamDesc":
        desc = cls(allowThisInit=True)
        # Constructor List
        desc.m_index = -1
        desc.m_color = color
        desc.m_kind = ParamKind.PARAM_TEXT
        desc.m_text = ""
        desc.m_target = None
        desc.m_valueType = valueType
        # end Constructor List

        if valueType is not None:
            desc.m_text = gs.gTfbParser.readPString()

            if type(text) == Ref:
                text.set(desc.m_text)

        elif text and gs.EDITOR_BUILD:
            if type(text) == Ref:
                desc.m_text = text.get()
            elif type(text) == str:
                desc.m_text = text

        if gs.EDITOR_BUILD:
            gs.TFB_PARAM_DESCS.append(desc)

        return desc

    @classmethod
    def Dropdown(
        cls, target: Ref[int], choices: list[str], link: Ref[int] | int
    ) -> "ParamDesc":
        desc = cls(allowThisInit=True)
        desc.m_index = -1
        desc.m_color = 0x616161
        desc.m_kind = ParamKind.PARAM_DROPDOWN
        desc.m_link = link
        desc.m_target = target

        desc.m_choices = choices

        if link != -1:
            target.set(gs.gTfbParser.readUint8())

        if gs.EDITOR_BUILD:
            gs.TFB_PARAM_DESCS.append(desc)

        return desc

    @classmethod
    def NumberInt32(
        cls, value: Ref[int], tag: Ref[int] | None, color: int
    ) -> "ParamDesc":
        desc = cls(allowThisInit=True)
        desc.m_index = -1
        desc.m_color = color
        desc.m_kind = ParamKind.PARAM_NUMBER
        desc.m_target = tag
        desc.m_value = value

        value.set(gs.gTfbParser.readInt32())

        if gs.EDITOR_BUILD:
            gs.TFB_PARAM_DESCS.append(desc)

        return desc

    @classmethod
    def NumberInt16(
        cls, value: Ref[int], tag: Ref[int] | None, color: int
    ) -> "ParamDesc":
        desc = cls(allowThisInit=True)
        desc.m_index = -1
        desc.m_color = color
        desc.m_kind = ParamKind.PARAM_NUMBER
        desc.m_target = tag
        desc.m_value = value

        value.set(gs.gTfbParser.readUint16())

        if gs.EDITOR_BUILD:
            gs.TFB_PARAM_DESCS.append(desc)

        return desc

    @classmethod
    def NumberInt8(
        cls, value: Ref[int], tag: Ref[int] | None, color: int
    ) -> "ParamDesc":
        desc = cls(allowThisInit=True)
        desc.m_index = -1
        desc.m_color = color
        desc.m_kind = ParamKind.PARAM_NUMBER
        desc.m_target = tag
        desc.m_value = value

        value.set(gs.gTfbParser.readUint8())

        if gs.EDITOR_BUILD:
            gs.TFB_PARAM_DESCS.append(desc)

        return desc

    @classmethod
    def NumberFloat32(
        cls, value: Ref[int], tag: Ref[int] | None, color: int
    ) -> "ParamDesc":
        desc = cls(allowThisInit=True)
        desc.m_index = -1
        desc.m_color = color
        desc.m_kind = ParamKind.PARAM_NUMBER
        desc.m_target = tag
        desc.m_value = value

        value.set(gs.gTfbParser.readFloat())

        if gs.EDITOR_BUILD:
            gs.TFB_PARAM_DESCS.append(desc)

        return desc

    @classmethod
    def Reference(
        cls, ref: Ref[FileScriptRef] | None, valueType: ScriptReference | None
    ) -> "ParamDesc":
        desc = cls(allowThisInit=True)
        if FLG_IsEditor:
            desc.m_index = -1
            desc.m_color = 0x616161
            desc.m_kind = ParamKind.PARAM_REFERENCE
            desc.m_valueType = valueType
            desc.m_target = ref

        _readRef = desc.ReadRef()
        if ref:
            ref.set(_readRef)

        if gs.EDITOR_BUILD:
            gs.TFB_PARAM_DESCS.append(desc)

        return desc

    def ReadRef(self) -> FileScriptRef:
        ref = gs.gTfbParser.readUint32()
        if ref == RefContstants.REF_NULL_WORD:
            return FileScriptRef.from_word(ref)

        ref = FileScriptRef.from_word(ref)

        idx = ref.index

        # GLOBALS
        if idx < LOCAL_BASE:
            isFindVariableTarget = False
            src: NameEntry = gs.TFB_SCOPES[0].table[idx]

            if require(gs.TFB_PARSING_OP).BlockType() == 6:
                isFindVariableTarget = (
                    require(cast("VariableFind", gs.TFB_PARSING_OP)).kind == -1
                )

            globalSymSlot = TFBFindGlobalSymbol(src.nameHash)
            if isFindVariableTarget or globalSymSlot < 0:
                srcName, srcSubTypeName, srcTypeName = SplitTypedName(src.name)

                src.refCount += 1

                if len(_tr.TFBTypeRegistry) == 0:
                    idx = ref
                else:
                    subTypeIdx = _tr.FindTypeIdx(srcSubTypeName)

                    if subTypeIdx is None:
                        idx = ref
                    else:
                        isRefSet = (
                            stricmp(
                                srcSubTypeName,
                                require(TFBType_ReferenceSet().GetTypeName()),
                            )
                            == 0
                        )
                        isUserRef = (
                            stricmp(
                                srcSubTypeName,
                                require(TFBType_UserReference.GetTypeName()),
                            )
                            == 0
                        )

                        if isRefSet or isUserRef:
                            if len(_tr.TFBTypeRegistry) == 0:
                                idx = ref
                            else:
                                typeIdx = _tr.FindTypeIdx(srcTypeName)
                                if typeIdx is None:
                                    idx = ref
                                else:
                                    if (
                                        _tr.TFBTypeRegistry[typeIdx]
                                        == TFBType_ValueInterface()
                                    ):
                                        valueType = TFBType_IntMeasurement
                                    else:
                                        valueType = _tr.TFBTypeRegistry[typeIdx]

                                    isUserReference = (
                                        stricmp(
                                            srcSubTypeName,
                                            TFBType_UserReference.GetTypeName(),
                                        )
                                        == 0
                                    )

                                    if isFindVariableTarget:
                                        op = cast(
                                            "VariableFind", require(gs.TFB_PARSING_OP)
                                        )
                                        kind = int(not isUserReference)

                                        src.refCount -= 1

                                        self.m_valueType = valueType
                                        op.valueType = valueType

                                        self.m_kind = ParamKind(kind)
                                        op.kind = kind

                                        return FileScriptRef.from_word(src.nameHash)

                                    refType = (
                                        TFBType_UserReference
                                        if isUserReference
                                        else TFBType_ReferenceSet()
                                    )
                                    globalSymSlot = refType.ResolveOrDeclareSymbol(
                                        None, srcName, valueType
                                    )
                        else:
                            globalSymSlot = require(
                                _tr.TFBTypeRegistry[subTypeIdx]
                            ).ResolveOrDeclareSymbol(None, srcName, None)
                            idx = ref

            else:
                if TFBGetSymbol(globalSymSlot) == None:
                    src.refCount += 1

            if gs.EXTENDED_DEBUG_MODE and globalSymSlot < 0:
                raise NotImplementedError(
                    f"No symbol slot for global {src.name!r}, is its type registered?"
                )

            # Replace symbol idx in ref with slot
            ref.index = globalSymSlot & 0x3FFFF

        if gs.TFB_PARSED_REF_TYPE is None:
            gs.TFB_PARSED_REF_TYPE = require(gs.TFB_CURRENT_SCRIPT).GetRefType(ref, -1)
        return ref


class RelOpParam:
    @staticmethod
    def RelOpParam(op: Ref[int]) -> ParamDesc:
        return ParamDesc.Dropdown(op, s_relOpNames, link=0)


class ArithOpParam:
    @staticmethod
    def ArithOpParam(op: Ref[int], numOps: int) -> ParamDesc:
        if numOps == 4:
            return ParamDesc.Dropdown(op, s_arithNames, 0)  # + - * /
        else:
            return ParamDesc.Dropdown(op, s_angleArithNames, 0)  # + -

s_scriptMode: list[str] = ["suspend script", "allow script"]
class ScriptModeParam:
    @staticmethod
    def ScriptModeParam(mode: Ref[int]) -> ParamDesc:
        return ParamDesc.Dropdown(mode, s_scriptMode, 0)


s_animChoices: list[str] = [
    "complex",
    "current",
    "ambient",
    "slowest move",
    "slow move",
    "fast move",
    "jump",
    "fall",
    "youch",
    "slide",
    "attack 1",
    "attack 2",
    "tumble",
    ">>extra anims|extra 1",
    "extra 2",
    "extra 3",
    "extra 4",
    "extra 5",
    "extra 6",
    "extra 7",
    "extra 8",
    "extra 9",
    "extra 10",
    "extra 11",
    "extra 12",
    "extra 13",
    "extra 14",
    "extra 15",
    "extra 16",
    "extra 17",
    "extra 18",
    "extra 19",
    "extra 20",
    "extra 21",
    "extra 22",
    "extra 23",
    "extra 24",
    "extra 25",
    "extra 26",
    "extra 27",
    "extra 28",
    "extra 29",
    "extra 30",
    "extra 31",
    "extra 32",
    "<<>>run_as_player anims|left turn",
    "right turn",
    "jump land slow",
    "jump land running",
    "jump land hard",
    "stop from full speed",
    "stop from slow speed",
    "running 180 change",
    "player 9",
    "player 10",
    "player 11",
    "player 12",
    "player 13",
    "player 14",
    "lean left slow",
    "lean left medium",
    "lean left fast",
    "lean right slow",
    "lean right medium",
    "lean right fast",
    "<<>>idle anim cycles|idle cycle 1 A",
    "idle cycle 1 B",
    "idle cycle 1 C",
    "idle trans 1 -> 2",
    "idle trans 1 -> 3",
    "idle cycle 2 A",
    "idle cycle 2 B",
    "idle cycle 2 C",
    "idle trans 2 -> 3",
    "idle trans 2 -> 1",
    "idle cycle 3 A",
    "idle cycle 3 B",
    "idle cycle 3 C",
    "idle trans 3 -> 1",
    "idle trans 3 -> 2",
    "<<",
]
class AnimationParam:
    @staticmethod
    def AnimationParam(anim: Ref[int], complex: bool) -> ParamDesc:
        if complex:
            choices = s_animChoices
        else:
            choices = s_animChoices[1:]

        return ParamDesc.Dropdown(anim, choices, 0)

s_orderChoices: list[str] = ["forward", "backward", "randomly"]
class SetDirectionParam:
    @staticmethod
    def SetDirectionParam(order: Ref[int]) -> ParamDesc:
        return ParamDesc.Dropdown(order, s_orderChoices, 0)


s_termKinds: list[str] = ["constant", "random"]


class ValueParam:
    @classmethod
    def ValueParam(
        cls,
        value: Ref[FileScriptValue],
        valueType: ScriptReference | None,
        unit: str,
        operatorCount: int,
    ) -> "ValueParam":
        valparam = cls()

        if value.get().tagA == FileScriptValueTag.VALUE_REFERENCE:
            value.get().tagA = FileScriptValueTag(gs.gTfbParser.readUint8())
        else:
            ParamDesc.Dropdown(
                Ref(value.get(), "tagA"), s_termKinds, Ref(value.get(), "termA")
            )

        if value.get().tagA == FileScriptValueTag.VALUE_REFERENCE and (
            valueType == None or TFBIsTypeOf(valueType, TFBType_IntMeasurement)
        ):
            ParamDesc.Reference(Ref(value.get().termA, "value"), TFBType_IntMeasurement)
            ArithOpParam.ArithOpParam(Ref(value.get(), "op"), operatorCount)

            if value.get().tagB == FileScriptValueTag.VALUE_REFERENCE:
                value.get().tagB = FileScriptValueTag(gs.gTfbParser.readUint8())
            else:
                ParamDesc.Dropdown(
                    Ref(value.get(), "tagB"), s_termKinds, Ref(value.get(), "termB")
                )

            if value.get().tagB == FileScriptValueTag.VALUE_REFERENCE:
                ParamDesc.Reference(
                    Ref(value.get().termB, "value"),
                    valueType=TFBType_IntMeasurement,
                )
            elif (value.get().tagB & 0xF0) == FileScriptValueTag.VALUE_INT:
                ParamDesc.NumberInt32(
                    Ref(value.get().termB, "value"),
                    Ref(value.get(), "tagB"),
                    0x616161,
                )
            elif (
                value.get().tagB & 0xF0 == FileScriptValueTag.VALUE_FLOAT
                or value.get().tagB & 0xF0 == FileScriptValueTag.VALUE_FLOAT_ALT
            ):
                value.get().tagB = FileScriptValueTag(
                    (value.get().tagB & 0x0F) | FileScriptValueTag.VALUE_FLOAT
                )
                ParamDesc.NumberFloat32(
                    Ref(value.get().termB, "value"), Ref(value.get(), "tagB"), 0x616161
                )

        else:
            value.get().tagB = FileScriptValueTag.VALUE_INT
            value.get().termB.value = 0
            value.get().op = 0

            if value.get().tagA == FileScriptValueTag.VALUE_REFERENCE:
                ParamDesc.Reference(
                    Ref(value.get().termA, "value"),
                    valueType=require(valueType).GetType(),
                )
            elif value.get().tagA & 0xF0 == FileScriptValueTag.VALUE_INT:
                ParamDesc.NumberInt32(
                    Ref(value.get().termA, "value"),
                    Ref(value.get(), "tagA"),
                    0x616161,
                )
            elif (
                value.get().tagA & 0xF0 == FileScriptValueTag.VALUE_FLOAT
                or value.get().tagA & 0xF0 == FileScriptValueTag.VALUE_FLOAT_ALT
            ):
                value.get().tagA = FileScriptValueTag(
                    (value.get().tagA & 0x0F) | FileScriptValueTag.VALUE_FLOAT
                )
                ParamDesc.NumberFloat32(
                    Ref(value.get().termA, "value"), Ref(value.get(), "tagA"), 0x616161
                )
            elif value.get().tagA & 0xF0 == FileScriptValueTag.VALUE_COLOR:
                # term A as 4 bytes: &a.rgba[0..3]
                value.get().termA.value = [0, 0, 0, 0]
                for i in range(4):
                    ParamDesc.NumberInt8(
                        Ref(value.get().termA.value, i),
                        Ref(value.get(), "tagA"),
                        0x616161,
                    )
            elif value.get().tagA & 0xF0 == FileScriptValueTag.VALUE_POINT:
                # term A as 2 halfwords: &a.xy[0..1]
                value.get().termA.value = [0, 0]
                for i in range(2):
                    ParamDesc.NumberInt16(
                        Ref(value.get().termA.value, i),
                        Ref(value.get(), "tagA"),
                        0x616161,
                    )

        ParamDesc.Text(unit, 0xFFFFFF)
        return valparam
