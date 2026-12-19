from typing import cast, override
from madformats.lib.parser import Parser

from .file_structs import FileScriptRef

from .util import require
from .constants import LOCAL_BASE, BlockKind, RefContstants

from .nametable import NameTable, SplitTypedName, TFBFindGlobalSymbol, TFBGetSymbol
from .opcodes.opbehavior import OpBehavior, OpShutDown, OpStartup, TFBType_Behavior, OpPreScript
from .valuetypes.referenceset import TFBType_ReferenceSet
from .valuetypes.userreference import TFBType_UserReference
from .opcodes.opcode import OpCode

# TODO: IMP from .variablefind import VariableFind
from .scriptreference import ScriptReference
from .namedobject import NamedObject
from .typeregistry import TFBTypeRegistry
from .valuetypes.valueinterface import TFBType_ValueInterface
from .valuetypes.intmeasurement import TFBType_IntMeasurement

from . import globals as gs

_DBG_UNREGISTERED_OPS: dict[str, int] = {}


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
        self.ops = [None] * (instrCount + 1)  # instrCount + Terminator

        # declCount = len(gs.TFB_SCOPES[1].table)
        self.locals = []
        self.localCount = 0

        typeRegistry: list[ScriptReference] = TFBTypeRegistry

        # [:-1] to exclude my::actor
        if gs.WRITE_VERBOSE_LOG:
            print("======== Loading Locals ========")
        for i, entry in enumerate(gs.TFB_SCOPES[1].table[:-1]):
            if gs.WRITE_VERBOSE_LOG:
                print()
                print("\t", i, entry.name)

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
                if gs.WRITE_VERBOSE_LOG:
                    print("\t\t-> Its a behavior")
                    print(f"\t\t-> DeclType: {declType}, TypeIdx: {typeIdx}")
                continue

            if _noTypeEntryFound:
                if gs.WRITE_VERBOSE_LOG:
                    print(
                        f"\t\t-> TYPE NOT IN REGISTRY: {declType}, using default (ValueInterface)"
                    )
                _typeToUse = TFBType_ValueInterface()
            else:
                _typeToUse = typeRegistry[typeIdx]

            if _typeToUse == TFBType_ValueInterface():
                valueType: ScriptReference = TFBType_IntMeasurement
            else:
                valueType: ScriptReference = typeRegistry[typeIdx]

            if declSubType == TFBType_UserReference.GetTypeName():  # XX::user::XX
                TFBType_UserReference.ResolveOrDeclareSymbol(self, declName, valueType)
                if gs.WRITE_VERBOSE_LOG:
                    print(
                        f"\t\t-> Its a user reference, valueType: {valueType.__class__.__name__}"
                    )

            else:  # Anything else interpretet as type set?
                TFBType_ReferenceSet.ResolveOrDeclareSymbol(self, declName, valueType)
                if gs.WRITE_VERBOSE_LOG:
                    print(
                        f"\t\t-> Its a ref set, valueType: {valueType.__class__.__name__}"
                    )

            if gs.WRITE_VERBOSE_LOG:
                print(f"\t\t-> ValueType: {valueType.__class__.__name__}")
                print(f"\t\t-> DeclType: {declType}, TypeIdx: {typeIdx}")

        if gs.WRITE_VERBOSE_LOG:
            print()
            print("================ Scopes ================")
            print("\t-> 01 - GLOBALS")
            print("\t", gs.TFB_SCOPES[0])
            print("\t-> 02 - LOCALS")
            print("\t", gs.TFB_SCOPES[1])
            print("\t-> 03 - UNK")
            print("\t", gs.TFB_SCOPES[2])

            print()
            print("============= Instructions =============")
            print("\tINSTR COUNT:", instrCount)

        gs.TFB_CURRENT_INSTRUCTION_IDX = 0
        if instrCount != 0:
            controlBlockIdx = 0
            while gs.TFB_CURRENT_INSTRUCTION_IDX < instrCount:
                opcode = gs.gTfbParser.readUint8()
                flags = gs.gTfbParser.readUint32()
                size = gs.gTfbParser.readUint8()

                gs.TFB_CURRENT_NEXT_INSTRUCTION_POS = gs.gTfbParser.offset + size

                if gs.WRITE_VERBOSE_LOG:
                    print()
                    if opcode != 0xFF:
                        print(
                            f"\t#{gs.TFB_CURRENT_INSTRUCTION_IDX} - {opcode} ({opcodeNames[opcode].name})"
                        )
                    else:
                        print(
                            f"\t#{gs.TFB_CURRENT_INSTRUCTION_IDX} - {opcode} (<CONTROL>)"
                        )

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
                        if gs.WRITE_VERBOSE_LOG:
                            print(
                                f"\t\t-> ⚠️⚠️⚠️ UNREGISTERED OPCODE TYPE {opcodeNames[opcode].name}, treating as OpComment ⚠️⚠️⚠️"
                            )
                            if _DBG_UNREGISTERED_OPS.get(opcodeNames[opcode].name):
                                _DBG_UNREGISTERED_OPS[opcodeNames[opcode].name] += 1
                            else:
                                _DBG_UNREGISTERED_OPS[opcodeNames[opcode].name] = 1
                        symIdx = TFBFindGlobalSymbol(0x7188F536)  # "comment:::op-code"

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

                    if gs.WRITE_VERBOSE_LOG:
                        print(f"\t\t-> Op was cloned as {op.__class__.__name__}")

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

        if gs.EXTENDED_DEBUG_MODE:
            print()
            print("======== UNREGISTRED OPS =======")
            print(f"\t TOTAL: {sum(_DBG_UNREGISTERED_OPS.values())}")
            print("\t", repr(_DBG_UNREGISTERED_OPS).replace(",", ",\n\t"))

        return True

    # end virtual

    def GetRefType(self, ref: FileScriptRef, mode: int) -> ScriptReference | None:
        scope = ref.scope

        _type: ScriptReference | None = None

        if ref.index == RefContstants.REF_FOUND:
            _type = self.GetPronounType(6)
        # elif index == RefContstants.REF_SENDER:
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

        if ref.index <= RefContstants.REF_SELF:
            if _type == None:
                return None
            if _type.GetType() == TFBType_UserReference and ref.member == 0:
                scope = 0

        if _type != None:
            if ref.member != 0:
                exposes = _type.GetExposes()
                _type = exposes[ref.member - 1]

            if mode == 0x65:
                _type = require(_type.GetBaseType()).GetType()
                assert _type

            elif mode != 3 and (scope != 0 or ref.sub != 0):
                isRefSet = _type.GetType() == TFBType_ReferenceSet
                if isRefSet:
                    _type = _type.GetBaseType()

                if _type != None and ref.sub != 0:
                    if isRefSet or scope != 0 or ref.member != 0:
                        exposes = _type.GetExposes()
                        _type = exposes[ref.sub - 1]

                    else:
                        exposes = require(_type.GetBaseType()).GetExposes()
                        _type = exposes[ref.sub - 1]

            if (require(_type).GetType() == TFBType_UserReference) and (mode != 6):
                return require(_type).GetBaseType()

        return _type

    def GetPronounType(self, kind: int) -> ScriptReference | None:
        for i in range(gs.TFB_CURRENT_INSTRUCTION_IDX - 1, -1, -1):
            op: OpCode | None = self.ops[i]
            if op == None:
                continue

            # Never look past start of current behavior
            if op.GetType() == TFBType_Behavior:
                break

            # ^controller accepts a controller block or a self block
            blockType = op.BlockType()
            if blockType != kind and not (
                kind == BlockKind.BLOCK_CONTROLLER and blockType == BlockKind.BLOCK_SELF
            ):
                continue

            # Block must still enclose current op
            # i + op.descendantSpan
            if i + (op.flags >> 0xB) < gs.TFB_CURRENT_INSTRUCTION_IDX:
                continue

            if kind == BlockKind.BLOCK_CONTROLLER:
                kind = BlockKind.BLOCK_SELF
                continue
            elif kind == BlockKind.BLOCK_ACTOR:
                # TODO: IMP
                # return TFBType_ScriptActor()
                return
            elif kind == BlockKind.BLOCK_FIND:
                # TODO: IMP cast(VariableFind, op).valueType.GetType()
                return
            else:
                # either self, subset or each
                # TODO: IMP
                # savedIdx = gs.TFB_CURRENT_INSTRUCTION_IDX
                # gs.TFB_CURRENT_INSTRUCTION_IDX = i
                # _type = self.GetRefType(op.ref, kind)
                # gs.TFB_CURRENT_INSTRUCTION_IDX = savedIdx
                # return _type
                return

        # TODO: IMP
        # return (kind == BlockKind.BLOCK_SELF) ? TFBType_ScriptActor() : NULL;
        return

    def InstantiateInto(self, inst: "OpContext"):
        pass

    def ExecuteNext(self) -> int:
        op: OpCode | None = self.ops[require(gs.TFB_CURRENT_INSTRUCTION_IDX)]
        gs.TFB_CURRENT_INSTRUCTION_IDX += 1
        if op == None:
            return 0

        return op.Execute() - 1
