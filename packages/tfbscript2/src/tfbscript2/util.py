from typing import TypeVar

T = TypeVar("T")

def unwrap[T](value: T | None, msg: str = "unexpected NULL") -> T:
    if value is None:
        raise ValueError(msg)
    return value
