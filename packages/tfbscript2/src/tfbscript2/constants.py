from enum import IntEnum

FLG_IsEditor = True

COL_KEYWORD = 0xAA0000
COL_WORD    = 0xFFFFFF
COL_VALUE   = 0x616161

FLT_MAX_F32 = 3.4028234663852886e38  # float value of FLT_MAX (bit pattern 0x7F7FFFFF)

class RefContstants(IntEnum):
    REF_LOCALS = 0x3FC0D
    REF_FOUND = 0x3FFFA
    REF_SENDER = 0x3FFFB
    REF_SUBSET = 0x3FFFC
    REF_EACH = 0x3FFFD
    REF_CONTROLLER = 0x3FFFE
    REF_SELF = 0x3FFFF
    REF_NULL_WORD = 0xFFFFFFFF

class BlockKind(IntEnum):
    BLOCK_CONTROLLER = 0
    BLOCK_SELF       = 2
    BLOCK_SUBSET     = 3
    BLOCK_ACTOR      = 4
    BLOCK_IFELSE     = 5
    BLOCK_FIND       = 6
    BLOCK_EACH       = 0x65

LOCAL_BASE = RefContstants.REF_LOCALS.value # All indices until LOCAL_BASE are globals
