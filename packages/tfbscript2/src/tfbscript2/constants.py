from enum import IntEnum

FLG_IsEditor = True

COL_KEYWORD = 0xAA0000
COL_WORD    = 0xFFFFFF
COL_VALUE   = 0x616161
W_LABEL     = 7

class RefContstants(IntEnum):
    REF_LOCALS = 0x3FC0D
    REF_FOUND = 0x3FFFA
    REF_SENDER = 0x3FFFB
    REF_SUBSET = 0x3FFFC
    REF_EACH = 0x3FFFD
    REF_CONTROLLER = 0x3FFFE
    REF_SELF = 0x3FFFF
    REF_NULL_WORD = 0xFFFFFFFF

LOCAL_BASE = RefContstants.REF_LOCALS.value # All indices until LOCAL_BASE are globals
