from .valueinterface import TFBType_ValueInterface
from .anglemeasurement import TFBType_AngleMeasurement
from .userreference import TFBType_UserReference
from .referenceset import TFBType_ReferenceSet
from .opbehavior import TFBType_Behavior
from .opcode import TFBType_OpCode

from . import globals as gs

from .scriptreference import ScriptReference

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
        #RegisterType(TFBType_Color());
        #RegisterType(TFBType_TwoD());
        RegisterType(TFBType_ReferenceSet)
        RegisterType(TFBType_UserReference)
        RegisterType(TFBType_OpCode())
        RegisterType(TFBType_Behavior)
        #RegisterType(TFBType_getActor());
        #RegisterType(TFBType_Message());
        #RegisterType(TFBType_Sound());
        #RegisterType(TFBType_Camera());
        #RegisterType(TFBType_Controller());
        #RegisterType(TFBType_Placement());
        #RegisterType(TFBType_Light());
        #RegisterType(TFBType_Particle());
        #RegisterType(TFBType_SurfaceAnim());
        #RegisterType(TFBType_System());

        #FUN_0043dee0();
        #FUN_0043df50();
        #FUN_0043c190();
        #TFBUser_GlobalPlacementRemoved();

        # Next Level Auto Load - var
        #FUN_0043c410()->ResolveOrDeclareSymbol((NamedObject *)TFBType_System(), NULL, NULL);

        # Game Running Time - var
        #FUN_0043c450()->ResolveOrDeclareSymbol((NamedObject *)TFBType_System(), NULL, NULL);

        gs.TFB_BUILTIN_SYMBOL_COUNT = GetGlobalSymbolCount();



    def __del__(self):
        global TYPE_REGISTRY_INIT_COUNT
        TYPE_REGISTRY_INIT_COUNT -= 1


TYPE_REGISTRY_INIT: TypeRegistryInit = TypeRegistryInit()
