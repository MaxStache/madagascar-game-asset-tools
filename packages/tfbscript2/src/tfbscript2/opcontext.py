from typing import cast, override
from madformats.lib.parser import Parser

from .valuetypes.scriptactor import TFBType_ScriptActor

from .opcodes.variablefind import VariableFind

from .file_structs import FileScriptRef, FileScriptValueTag

from .util import bgr_to_rgb, require
from .constants import LOCAL_BASE, BlockKind, RefContstants

from .nametable import NameTable, SplitTypedName, TFBFindGlobalSymbol, TFBGetSymbol, DbgSymbolName
from .opcodes.opbehavior import OpBehavior, OpShutDown, OpStartup, TFBType_Behavior, OpPreScript
from .valuetypes.referenceset import TFBType_ReferenceSet
from .valuetypes.userreference import TFBType_UserReference
from .opcodes.opcode import OpCode

from .scriptreference import ScriptReference
from .namedobject import NamedObject
from .typeregistry import TFBTypeRegistry
from .valuetypes.valueinterface import TFBType_ValueInterface
from .valuetypes.intmeasurement import TFBType_IntMeasurement

from . import globals as gs

_DBG_UNREGISTERED_OPS: dict[str, int] = {}
# instruction idx -> opcode name, for ops that were cloned as OpComment (reset per Load)
_DBG_UNREGISTERED_AT: dict[int, str] = {}

_DBG_PRONOUN_NAMES: dict[int, str] = {
    BlockKind.BLOCK_CONTROLLER: "controller",
    BlockKind.BLOCK_SUBSET: "subset",
    BlockKind.BLOCK_FIND: "found",
    BlockKind.BLOCK_EACH: "each",
}


class OpContext(NamedObject):
    behaviorInstructionIndex: int
    startTime: int
    pausedAt: int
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
        _DBG_UNREGISTERED_AT.clear()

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
                TFBType_ReferenceSet().ResolveOrDeclareSymbol(self, declName, valueType)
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
                        _DBG_UNREGISTERED_AT[gs.TFB_CURRENT_INSTRUCTION_IDX] = opcodeNames[opcode].name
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

                    if gs.PRINT_PARAM_DESCS:
                        _row_output = ""
                        for d in gs.TFB_PARAM_DESCS:
                            r, g, b = bgr_to_rgb(d.m_color)
                            # choose black or white text depending on how bright the background is
                            luminance = 0.299 * r + 0.587 * g + 0.114 * b
                            fg = "30" if luminance > 128 else "97"
                            _row_output += f"\x1b[48;2;{r};{g};{b}m\x1b[{fg}m"
                            if d.m_kind.value == 7:
                                _row_output += d.m_text if hasattr(d, "m_text") else "NO TEXT"
                            elif d.m_kind.value == 0:
                                _row_output += DbgSymbolName(d.m_target.get().index) # type: ignore
                            elif d.m_kind.value == 5:
                                assert d.m_target is not None # type: ignore
                                value = d.m_target.get() # type: ignore
                                if d.m_choices == ["constant", "random"]:
                                    if value == FileScriptValueTag.VALUE_REFERENCE:
                                        continue                          # variable: no dropdown
                                    value &= 0x0F                            # constant / random
                                _row_output += d.m_choices[value]

                            elif d.m_kind.value == 3:
                                _row_output += str(d.m_value.get()) if d.m_value else "NO VALUE" # type: ignore
                            else:
                                _row_output += f"-{d.m_kind}: {d.m_kind.value}-"

                            _row_output += "\x1b[0m  "

                        _row_output += "\x1b[0m"

                        if _row_output != "\x1b[0m":
                            print(_row_output) # type: ignore
                        else:
                            print(gs.TFB_PARAM_DESCS)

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

        if gs.EXTENDED_DEBUG_MODE and gs.WRITE_VERBOSE_LOG:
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
        elif ref.index == RefContstants.REF_SENDER:
            _type = TFBType_ScriptActor()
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
                try:
                    _type = exposes[ref.member - 1]
                except IndexError:
                    raise IndexError(f"Tried to load expose slot {ref.member -1}, but last slot is {len(exposes)-1}")

            if mode == 0x65:
                _type = require(_type.GetBaseType()).GetType()
                assert _type

            elif mode != 3 and (scope != 0 or ref.sub != 0):
                isRefSet = _type.GetType() == TFBType_ReferenceSet()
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
                return TFBType_ScriptActor()
            elif kind == BlockKind.BLOCK_FIND:
                return cast(VariableFind, op).valueType.GetType()
            else:
                raise NotImplementedError()
                # either self, subset or each
                # savedIdx = gs.TFB_CURRENT_INSTRUCTION_IDX
                # gs.TFB_CURRENT_INSTRUCTION_IDX = i
                # _type = self.GetRefType(op.ref, kind)
                # gs.TFB_CURRENT_INSTRUCTION_IDX = savedIdx
                # return _type
                return

        if kind == BlockKind.BLOCK_SELF:
            return TFBType_ScriptActor()

        if gs.EXTENDED_DEBUG_MODE:
            self._DbgRaiseMissingEnclosingOp(kind)
        return None

    def _DbgRaiseMissingEnclosingOp(self, kind: int):
        curIdx = gs.TFB_CURRENT_INSTRUCTION_IDX
        parsingOp = gs.TFB_PARSING_OP
        opName = parsingOp.GetName() if parsingOp is not None else "?"
        pronoun = _DBG_PRONOUN_NAMES.get(kind, f"kind {kind}")

        msg = (
            f"Pronoun '{pronoun}' in op #{curIdx} ({opName}) has no enclosing "
            f"block of kind {BlockKind(kind).name}"
        )
        prior = [i for i in _DBG_UNREGISTERED_AT if i < curIdx]
        if prior:
            i = max(prior)
            msg += f"; nearest preceding unregistered op: #{i} {_DBG_UNREGISTERED_AT[i]}"
        raise LookupError(msg)
        
    def InstantiateInto(self, inst: "OpContext"):
        pass

    def ExecuteNext(self) -> int:
        op: OpCode | None = self.ops[require(gs.TFB_CURRENT_INSTRUCTION_IDX)]
        gs.TFB_CURRENT_INSTRUCTION_IDX += 1
        if op == None:
            return 0

        return op.Execute() - 1
