from .valuetypes.scriptsprite import TFBType_ScriptSprite

from . import globals as gs
from .opcodes.opbehavior import TFBType_Behavior
from .opcodes.opcode import TFBType_OpCode
from .scriptreference import ScriptReference
from .util import require, stricmp
from .valuetypes.anglemeasurement import TFBType_AngleMeasurement
from .valuetypes.colormeasurement import TFBType_ColorMeasurement
from .valuetypes.referenceset import TFBType_ReferenceSet
from .valuetypes.scriptactor import TFBType_ScriptActor
from .valuetypes.scriptsound import TFBType_Sound
from .valuetypes.userreference import TFBType_UserReference
from .valuetypes.valueinterface import TFBType_ValueInterface
from .valuetypes.scriptmessage import TFBType_ScriptMessage


# TODO:  add  extern int g_builtinSymbolCount; extern int g_nGlobalEntityCount;

TYPE_REGISTRY_INIT_COUNT: int = 0
TFBTypeRegistry: list[ScriptReference] = []


def RegisterType(type: ScriptReference):
    TFBTypeRegistry.append(type)
    # TODO: ADD


def GetGlobalSymbolCount() -> int:
    return len(gs.TFB_GLOBAL_SYMBOLS)


class TypeRegistryInit:
    def __init__(self) -> None:
        global TYPE_REGISTRY_INIT_COUNT
        TYPE_REGISTRY_INIT_COUNT += 1

        RegisterType(TFBType_ValueInterface())
        RegisterType(TFBType_AngleMeasurement)
        RegisterType(TFBType_ColorMeasurement)
        # RegisterType(TFBType_TwoD());
        RegisterType(TFBType_ReferenceSet())
        RegisterType(TFBType_UserReference)
        RegisterType(TFBType_OpCode())
        RegisterType(TFBType_Behavior)
        RegisterType(TFBType_ScriptActor())
        RegisterType(TFBType_ScriptMessage())
        RegisterType(TFBType_Sound())
        # RegisterType(TFBType_Camera());
        # RegisterType(TFBType_Controller());
        RegisterType(TFBType_ScriptSprite())
        # RegisterType(TFBType_Light());
        # RegisterType(TFBType_Particle());
        # RegisterType(TFBType_ScriptVertAnim());
        # RegisterType(TFBType_System());

        # FUN_0043dee0();
        # FUN_0043df50();
        # FUN_0043c190();
        # TFBUser_GlobalPlacementRemoved();

        # Next Level Auto Load - var
        # FUN_0043c410()->ResolveOrDeclareSymbol((NamedObject *)TFBType_System(), NULL, NULL);

        # Game Running Time - var
        # FUN_0043c450()->ResolveOrDeclareSymbol((NamedObject *)TFBType_System(), NULL, NULL);

        gs.TFB_BUILTIN_SYMBOL_COUNT = GetGlobalSymbolCount()

    def __del__(self):
        global TYPE_REGISTRY_INIT_COUNT
        TYPE_REGISTRY_INIT_COUNT -= 1


# Initialized in __init__.py
TYPE_REGISTRY_INIT: TypeRegistryInit | None = None


def FindTypeIdx(name: str) -> int | None:
    for i, t in enumerate(TFBTypeRegistry):
        if stricmp(require(t.GetTypeName()), name) == 0:
            return i
    return None
