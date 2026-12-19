from .valuetypes.intmeasurement import TFBType_IntMeasurement
from .valuetypes.valueinterface import TFBType_ValueInterface

from .valuetypes.referenceset import TFBType_ReferenceSet
from .valuetypes.userreference import TFBType_UserReference

from .typeregistry import FindTypeIdx, TFBTypeRegistry

from .file_structs import FileScriptRef

from .util import require, stricmp
from .nametable import NameEntry, SplitTypedName, TFBFindGlobalSymbol, TFBGetSymbol
from .constants import FLG_IsEditor, LOCAL_BASE, RefContstants
from . import globals as gs


class ParamDesc:
    def __init__(
        self,
        label: str = "",
        col: int = 0,
        k: int = 0,
        ch: list[str] | None = None,
        tgt: str | None = None,
    ):
        if FLG_IsEditor:
            self.text = label
        else:
            self.text = ""  # +0x000 char[256]
        self.index = -1  # +0x100
        self.unk104 = None
        self.colour = col  # +0x108, editor leftover
        self.kind = k  # +0x10C  1 = set, 0 = user
        self.valueType = None  # +0x110
        self.unk114 = None
        self.target = tgt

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

            # if require(gs.TFB_PARSING_OP).BlockType() == 6:
            #    isFindVariableTarget = (
            #        require(cast(VariableFind, gs.TFB_PARSING_OP)).kind == -1
            #    )

            globalSymSlot = TFBFindGlobalSymbol(src.nameHash)
            if isFindVariableTarget or globalSymSlot < 0:
                srcName, srcSubTypeName, srcTypeName = SplitTypedName(src.name)

                src.refCount += 1

                if len(TFBTypeRegistry) == 0:
                    idx = ref
                else:
                    subTypeIdx = FindTypeIdx(srcSubTypeName)

                    if subTypeIdx is None:
                        idx = ref
                    else:
                        isRefSet = (
                            stricmp(
                                srcSubTypeName,
                                require(TFBType_ReferenceSet.GetTypeName()),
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
                            if len(TFBTypeRegistry) == 0:
                                idx = ref
                            else:
                                typeIdx = FindTypeIdx(srcTypeName)
                                if typeIdx is None:
                                    idx = ref
                                else:
                                    if (
                                        TFBTypeRegistry[typeIdx]
                                        == TFBType_ValueInterface()
                                    ):
                                        valueType = TFBType_IntMeasurement
                                    else:
                                        valueType = TFBTypeRegistry[typeIdx]

                                    isUserReference = (
                                        stricmp(
                                            srcSubTypeName,
                                            TFBType_UserReference.GetTypeName(),
                                        )
                                        == 0
                                    )

                                    if isFindVariableTarget:
                                        """   src->uses = src->uses - 1;
                                              (this->extra).valueType = (ScriptReference *)valueType;
                                              tfb_parsingOp[2].vtable = valueType;
                                              this->kind = (uint)(!isUserReference);
                                              tfb_parsingOp[2].flags = (uint)(!isUserReference);
                                              *ref = src->nameHash;
                                              return;"""
                                        raise NotImplementedError()

                                    refType = (
                                        TFBType_UserReference
                                        if isUserReference
                                        else TFBType_ReferenceSet
                                    )
                                    globalSymSlot = refType.ResolveOrDeclareSymbol(
                                        None, srcName, valueType
                                    )
                        else:
                            globalSymSlot = require(
                                TFBTypeRegistry[subTypeIdx]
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
