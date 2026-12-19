from typing import TYPE_CHECKING, cast, override, final

from .util import require

from . import globals as gs

from .constants import LOCAL_BASE

from .nametable import BuildTypedName, SymbolScope, NameHashNoCase, TFBFindGlobalSymbol, TFBGetSymbol
from .namedobject import NamedObject

if TYPE_CHECKING:
    from .opcontext import OpContext


class ScriptReference(NamedObject):
    @override
    def GetName(self) -> str | None:
        return None

    @override
    def GetTypeName(self) -> str | None:
        return self.GetName()

    def ChangeRefCount(self, delta: int) -> int:
        return 0

    def GetType(self) -> "ScriptReference | None":
        return None

    def GetBaseType(self) -> "ScriptReference | None":
        return None

    def GetKind(self) -> int:
        return 2

    def GetExposesOverride(self) -> list[type["ScriptReference"]]:
        """This function should return the classes the class exposes"""
        return []

    def SetReferent(
        self, newReferent: "ScriptReference | None", owner: "ScriptReference | None"
    ):
        return

    def Deref(self, owner: "ScriptReference", flag: int) -> "ScriptReference | None":
        return self

    def ResetStatics(self):
        return

    # --- end virtual

    def ResolveOrDeclareSymbol(
        self, owner: NamedObject | None, name: str | None, valueType: "ScriptReference | None"
    ) -> int:
        from .valuetypes.userreference import TFBType_UserReference, UserReference
        from .valuetypes.referenceset import TFBType_ReferenceSet
        from .opcodes.opbehavior import OpBehavior
        from .nametable import SymbolTableEntry

        if not gs.GUARD_TFB_GLOBAL_SYMBOLS:
            gs.TFB_SCOPES = [SymbolScope(), SymbolScope(), SymbolScope()]
            gs.TFB_GLOBAL_SYMBOLS = []
            gs.GUARD_TFB_GLOBAL_SYMBOLS = True

        hashedName = NameHashNoCase(BuildTypedName(self, name, valueType))

        if owner != None and owner.GetTypeName() == "TFB Script":
            owner = cast("OpContext", owner)

            created: ScriptReference | None = None
            if self == TFBType_UserReference:
                created = UserReference(str(hashedName), valueType, None, 0)
            elif self == TFBType_ReferenceSet:
                # created = UserSet(hashedName, valueType)
                # TODO: Imp, missing UserSet
                raise NotImplementedError(
                    "self == TFBType_ReferenceSet case not implemented in ResolveOrDeclareSymbol"
                )
            else:
                b = OpBehavior(str(hashedName))
                b.startPC = 0
                gs.TFB_SCRIPT_ARENA.append(b)
                created = b

            owner.localCount += 1
            owner.locals.append(created)

            created.ChangeRefCount(1)
            return -1

        idx = TFBFindGlobalSymbol(hashedName)
        if idx != -1:
            existing: ScriptReference = (
                require(gs.TFB_GLOBAL_SYMBOLS[idx].obj)
                if idx < LOCAL_BASE
                else require(gs.TFB_CURRENT_SCRIPT).locals[idx - LOCAL_BASE]
            )
            return -1 if existing == self else idx

        obj: ScriptReference
        flag: int = 0
        if self == TFBType_UserReference:
            obj = UserReference(str(hashedName), valueType, None, 0)
        elif self == TFBType_ReferenceSet:
            # obj = UserSet(hashedName, valueType)
            # TODO: Imp, missing UserSet
            raise NotImplementedError(
                    "self == TFBType_ReferenceSet case not implemented in ResolveOrDeclareSymbol"
            )  
        # TODO: Imp, missing TFBType_ScriptMessage
        #elif self == TFBType_ScriptMessage:
        #    pass
        else:
            obj = self
            if gs.TFB_BUILTIN_SYMBOL_COUNT != 0 and self.GetType() == self:
                flag = 1


        idx = len(gs.TFB_GLOBAL_SYMBOLS)
        gs.TFB_GLOBAL_SYMBOLS.append(SymbolTableEntry(obj, flag, hashedName))

        sym = TFBGetSymbol(idx)

        if sym is not None:
            sym.ChangeRefCount(1)

        return idx

    # --- end funcs

    # region Expose Helper
    _exposes: list["ScriptReference"] | None = None

    @final
    def _get_exposes(
        self, exposeClasses: list[type["ScriptReference"]]
    ) -> list["ScriptReference"]:
        cls = self.__class__
        cache = cls.__dict__.get("_exposes")      # only this classes own cache, never a parents
        if cache is None:
            cache = [c() for c in exposeClasses]
            cls._exposes = cache                  # stored on this class only
        return cache

    def GetExposes(self) -> list["ScriptReference"]:
        return self._get_exposes(self.GetExposesOverride())

    # endregion
