from __future__ import annotations

from typing import TYPE_CHECKING

from madformats.lib.parser import Parser

if TYPE_CHECKING:
    from .opcodes.opcode import OpCode
    from .opcontext import OpContext
    from .nametable import SymbolScope, SymbolTableEntry
    from .scriptreference import ScriptReference
    from .referencereader import ParamDesc

from .constants import FLG_IsEditor

#-----REWRITE CONFIG-----

EXTENDED_DEBUG_MODE: bool = True
EXTENDED_OP_CLONING: bool = True

WRITE_VERBOSE_LOG: bool = False

EDITOR_BUILD: bool = FLG_IsEditor
PRINT_PARAM_DESCS: bool = True

#-------------------

TFB_SCRIPT_ARENA: list[OpCode] = []
TFB_CURRENT_INSTRUCTION_IDX: int = 0
TFB_CURRENT_NEXT_INSTRUCTION_POS: int = 0
TFB_CURRENT_SCRIPT: OpContext | None = None

TFB_LOAD_TYPE_NAME: str | None = None
TFB_PARSINTFB_OP: OpCode | None = None
TFB_PARSED_REF_TYPE: ScriptReference | None = None
TFB_PARSING_OP: OpCode | None = None
TFB_PARAM_DESCS: list[ParamDesc] = []

TFB_BUILTIN_SYMBOL_COUNT: int = 0

GUARD_TFB_GLOBAL_SYMBOLS = False
TFB_GLOBAL_SYMBOLS: list[SymbolTableEntry] = []

gTfbParser: Parser = Parser(b"")
TFB_SCOPES: list[SymbolScope] = []


# Sound Settings
TFB_SoundStreamCount: int = 0
TFB_EffectsVolume: int = 0
TFB_MusicVolume: int = 0
TFB_EnvType: int = 0
TFB_EnvLevel: float = 0.0