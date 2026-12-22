from typing import override

from ..util import require

from .referenceset import ReferenceSet
from ..scriptreference import ScriptReference


class UserSet(ReferenceSet):
    refCount: int
    name: str
    elementType: ScriptReference

    def __init__(
        self,
        name: str,
        _type: ScriptReference | None,
    ):
        super().__init__()
        self.refCount = 0
        self.name = name
        self.elementType = require(_type)

    @classmethod
    def FromSet(cls, src: ReferenceSet, shuffle: bool) -> "UserSet":
        self = cls.__new__(cls)
        ReferenceSet.__init__(self)
        self.refCount = 0
        self.name = require(src.GetName())
        self.elementType = require(src.GetBaseType())
        self.Assign(src, shuffle)
        return self

    @override
    def GetName(self) -> str | None:
        return self.name

    @override
    def ChangeRefCount(self, delta: int) -> int:
        self.refCount += delta

        if self.refCount == 0:
            self.Clear()
            return 0

        return self.refCount

    @override
    def GetBaseType(self) -> ScriptReference | None:
        return self.elementType

    @override
    def GetKind(self) -> int:
        return 2

    # --- end override