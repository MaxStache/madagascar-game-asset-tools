from typing import cast, override
from madformats.lib.parser import Parser

from .file_structs import FileScriptRef

from .util import unwrap
from .constants import LOCAL_BASE, RefContstants

from .nametable import NameTable, SplitTypedName, TFBFindGlobalSymbol, TFBGetSymbol
from .opbehavior import OpBehavior, OpShutDown, OpStartup, TFBType_Behavior, OpPreScript
from .referenceset import TFBType_ReferenceSet
from .userreference import TFBType_UserReference
from .opcode import OpCode
from .scriptreference import ScriptReference
from .namedobject import NamedObject
from .typeregistry import TFBTypeRegistry
from .valueinterface import TFBType_ValueInterface
from .intmeasurement import TFBType_IntMeasurement

from . import globals as gs


class OpContext(NamedObject):
    behaviorInstructionIndex: int
    startTime: int
    pauseStartTime: int
    ops: list[OpCode | None]
    localCount: int
    locals: list[ScriptReference]

    @override
    def GetName(self) -> str | None:
        return "script"

    @override
    def GetTypeName(self) -> str | None:
        return "TFB Script"

    def Load(self, typeName: str, data: bytes) -> bool:
        gs.gTfbParser = Parser(data)

        gs.TFB_LOAD_TYPE_NAME = typeName

        magic = gs.gTfbParser.readPString()
        if magic != self.GetTypeName():
            return False

        arenaDwords = gs.gTfbParser.readUint32()
        if arenaDwords == 0:
            return False

        gs.TFB_SCRIPT_ARENA = []

        savedCurrentScript = gs.TFB_CURRENT_SCRIPT
        savedInstrIdx = gs.TFB_CURRENT_INSTRUCTION_IDX
        gs.TFB_CURRENT_SCRIPT = self

        opcodeNames = NameTable()
        opcodeNames.Read()
        gs.TFB_SCOPES[0].table.Read()
        gs.TFB_SCOPES[1].table.Read()

        instrCount = gs.gTfbParser.readUint32()

        if (
            instrCount < 3
        ):  # Valid scripts needs at least OpPreScript OpStartUp and OpShutdown
            instrCount = 0
        self.ops = [None] * (instrCount + 1)

        # declCount = len(gs.TFB_SCOPES[1].table)
        self.locals = []
        self.localCount = 0

        typeRegistry: list[ScriptReference] = TFBTypeRegistry

        # [:-1] to exclude my::actor
        print("======== Loading Locals ========")
        for i, entry in enumerate(gs.TFB_SCOPES[1].table[:-1]):
            print()
            print(i, entry.name)

            declName, declSubType, declType = SplitTypedName(entry.name)

            # Find the Type Index
            _noTypeEntryFound = True
            typeIdx = 0
            for t in typeRegistry:
                if declType == t.GetName():
                    _noTypeEntryFound = False
                    break
                typeIdx += 1

            if declSubType == TFBType_Behavior.GetTypeName():
                TFBType_Behavior.ResolveOrDeclareSymbol(self, declName, None)
                print("\t-> Its a behavior")
                print(f"\t-> DeclType: {declType}, TypeIdx: {typeIdx}")
                continue

            if _noTypeEntryFound:
                print(
                    f"\t-> TYPE NOT IN REGISTRY: {declType}, using default (ValueInterface)"
                )
                _typeToUse = TFBType_ValueInterface
            else:
                _typeToUse = typeRegistry[typeIdx]

            if _typeToUse == TFBType_ValueInterface:
                valueType: ScriptReference = TFBType_IntMeasurement
            else:
                valueType: ScriptReference = typeRegistry[typeIdx]

            if declSubType == TFBType_UserReference.GetTypeName():  # XX::user::XX
                TFBType_UserReference.ResolveOrDeclareSymbol(self, declName, valueType)
                print(
                    f"\t-> Its a user reference, valueType: {valueType.__class__.__name__}"
                )

            else:  # Anything else interpretet as type set?
                TFBType_ReferenceSet.ResolveOrDeclareSymbol(self, declName, valueType)
                print(f"\t-> Its a ref set, valueType: {valueType.__class__.__name__}")

            print(f"\t-> ValueType: {valueType.__class__.__name__}")
            print(f"\t-> DeclType: {declType}, TypeIdx: {typeIdx}")

        print()
        print("============= Instructions =============")
        print("INSTR COUNT:", instrCount)

        gs.TFB_CURRENT_INSTRUCTION_IDX = 0
        if instrCount != 0:
            controlBlockIdx = 0
            while gs.TFB_CURRENT_INSTRUCTION_IDX < instrCount:
                opcode = gs.gTfbParser.readUint8()
                flags = gs.gTfbParser.readUint32()
                size = gs.gTfbParser.readUint8()

                gs.TFB_CURRENT_NEXT_INSTRUCTION_POS = gs.gTfbParser.offset + size

                print()
                if opcode != 0xFF:
                    print(
                        gs.TFB_CURRENT_INSTRUCTION_IDX,
                        opcode,
                        opcodeNames[opcode].name,
                    )
                else:
                    print(gs.TFB_CURRENT_INSTRUCTION_IDX, opcode, "<CONTROL>")

                op: OpCode | None
                if opcode == 0xFF:
                    if controlBlockIdx == 0:
                        op = OpPreScript("PRESCRIPT")
                    elif controlBlockIdx == 1:
                        op = OpStartup("STARTUP")
                    elif controlBlockIdx == 2:
                        op = OpShutDown("SHUTDOWN")
                    else:
                        if controlBlockIdx == 3:
                            cast(
                                OpBehavior, self.ops[0]
                            ).startPC = gs.TFB_CURRENT_INSTRUCTION_IDX

                        tmp = self.locals[controlBlockIdx - 3]  # Its a behavior
                        assert isinstance(tmp, OpBehavior), (
                            f"Expected OpBehavior, got {type(tmp).__name__}"
                        )
                        op = tmp

                    op.startPC = gs.TFB_CURRENT_INSTRUCTION_IDX

                    controlBlockIdx += 1
                elif (flags & 0x40) == 0:  # Is not Disabled?
                    symIdx = TFBFindGlobalSymbol(opcodeNames[opcode].nameHash)

                    if symIdx == -1:
                        print(
                            f"\t-> UNREGISTERED OPCODE TYPE {opcodeNames[opcode].name}"
                        )

                    opProto: OpCode
                    if symIdx < LOCAL_BASE:
                        opProto = cast(OpCode, gs.TFB_GLOBAL_SYMBOLS[symIdx].obj)
                    else:
                        opProto = cast(OpCode, self.locals[symIdx - LOCAL_BASE])

                    op = opProto.Clone()
                else:
                    op = None

                if op is not None:
                    op.flags = flags
                    gs.TFB_PARAM_DESCS = []
                    gs.TFB_PARSED_REF_TYPE = None
                    gs.TFB_PARSING_OP = op
                    op.Parse()
                    print(f"\t-> Cloned, Op Class Name: {op.__class__.__name__}")

                if self.ops:
                    self.ops[gs.TFB_CURRENT_INSTRUCTION_IDX] = None

                gs.gTfbParser.offset = gs.TFB_CURRENT_NEXT_INSTRUCTION_POS

                self.ops[gs.TFB_CURRENT_INSTRUCTION_IDX] = op
                gs.TFB_CURRENT_INSTRUCTION_IDX += 1
                gs.TFB_CURRENT_NEXT_INSTRUCTION_POS = 0

        self.ops[gs.TFB_CURRENT_INSTRUCTION_IDX] = None  # Terminator

        gs.TFB_CURRENT_INSTRUCTION_IDX = savedInstrIdx
        gs.TFB_CURRENT_SCRIPT = savedCurrentScript

        gs.TFB_SCOPES[0].table.clear()
        gs.TFB_SCOPES[1].table.clear()

        return True

    # end virtual

    def TFBGetRefType(self, ref: FileScriptRef, mode: int) -> ScriptReference | None:
        index = ref.index
        scope = ref.scope

        _type: ScriptReference | None = None
        if index == RefContstants.REF_FOUND:
            _type = self.GetPronounType(6)
        #elif index == RefContstants.REF_SENDER:
        # TODO: Missing TFBType_ScriptActor
        #    _type = TFBType_ScriptActor
        elif ref.index == RefContstants.REF_SUBSET:
            _type = self.GetPronounType(3)
        elif ref.index == RefContstants.REF_EACH:
            _type = self.GetPronounType(0x65)
        elif ref.index == RefContstants.REF_CONTROLLER:
            _type = self.GetPronounType(0)
        elif ref.index == RefContstants.REF_SELF:
            _type = self.GetPronounType(2)
        else:
            _type = TFBGetSymbol(ref.index)

        if _type == None:
            return None

        if ref.index >= RefContstants.REF_SUBSET:
            # TODO: IMP
            # _type = FUN_00129798(self, pronounKind);
            pass
        elif ref.index != RefContstants.REF_SENDER:
            if _type.GetType() == TFBType_UserReference and ref.member == 0:
                scope = 0

        # RESOLVE MEMBER
        if ref.member != 0:
            exposes = _type.GetExposes()
            _type = exposes[ref.member - 1]

        # RESOLVE SUB

        if (_type.GetType() == TFBType_UserReference) and (mode != 6):
            _type = _type.GetBaseType()

        print(_type)

        return _type

    def GetPronounType(self, kind: int):
        pass

    def InstantiateInto(self, inst: "OpContext"):
        pass

    def ExecuteNext(self) -> int:
        op: OpCode | None = self.ops[unwrap(gs.TFB_CURRENT_INSTRUCTION_IDX)]
        gs.TFB_CURRENT_INSTRUCTION_IDX += 1
        if op == None:
            return 0

        return op.Execute() - 1
