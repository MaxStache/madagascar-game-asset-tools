FLT_MAX = 0x7F7FFFFF

# Game.exe 0x00558cfa
_MSVC_Rand_Seed: int = 1


def srand(seed: int) -> None:
    global _MSVC_Rand_Seed
    _MSVC_Rand_Seed = seed & 0xFFFFFFFF


def rand() -> int:
    global _MSVC_Rand_Seed
    _MSVC_Rand_Seed = (_MSVC_Rand_Seed * 0x343FD + 0x269EC3) & 0xFFFFFFFF
    return (_MSVC_Rand_Seed >> 16) & 0x7FFF
