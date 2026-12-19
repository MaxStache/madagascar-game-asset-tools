from typing import TypeVar

T = TypeVar("T")


def require[T](value: T | None, msg: str = "unexpected NULL") -> T:
    if value is None:
        raise ValueError(msg)
    return value


def stricmp(a: str | bytes, b: str | bytes) -> int:
    """Port of MSVC _stricmp"""

    if isinstance(a, str):
        a = a.encode("latin-1")
    if isinstance(b, str):
        b = b.encode("latin-1")

    i = 0
    while True:
        c1 = a[i] if i < len(a) else 0
        c2 = b[i] if i < len(b) else 0
        if 0x41 <= c1 <= 0x5A:
            c1 += 0x20
        if 0x41 <= c2 <= 0x5A:
            c2 += 0x20
        if c1 == 0 or c1 != c2:
            return c1 - c2
        i += 1
