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


def bgr_to_rgb(c: int) -> tuple[int, int, int]:
    r = c & 0xFF
    g = (c >> 8) & 0xFF
    b = (c >> 16) & 0xFF
    return r, g, b


class Ref[T]:
    def __init__(self, obj: object, key: str | int) -> None:
        self.obj = obj
        self.key = key

    def get(self) -> T:
        if isinstance(self.key, int):
            return self.obj[self.key]  # type: ignore
        return getattr(self.obj, self.key)

    def set(self, value: T) -> None:
        if isinstance(self.key, int):
            self.obj[self.key] = value  # type: ignore
        else:
            setattr(self.obj, self.key, value)

def to_s16(v: int) -> int:
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def to_s32(v: int) -> int:
    v &= 0xFFFFFFFF
    return v - 0x100000000 if v & 0x80000000 else v