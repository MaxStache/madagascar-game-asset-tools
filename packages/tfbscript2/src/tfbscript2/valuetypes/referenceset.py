from typing import override

from ..c_stdlib import FLT_MAX, rand
from ..scriptreference import ScriptReference
from .intmeasurement import IntMeasurement


class ReferenceSet(IntMeasurement):
    sorted: bool
    count: int
    version: int
    data: list[tuple[float, ScriptReference]]  # tuple: sortKey, member
    
    def __init__(self, sorted: bool = True):
        self.sorted = sorted
        self.count = 0
        self.version = 0
        self.data: list[tuple[float, ScriptReference]] = [] 

    def __copy__(self) -> "ReferenceSet":
        # C++ copy constructor: copies the header, allocates a new array with the same entries
        dst = ReferenceSet(self.sorted)
        dst.count = self.count
        dst.version = self.version
        dst.data = list(self.data)
        return dst

    @override
    def GetName(self) -> str | None:
        return "set"

    @override
    def GetType(self) -> ScriptReference | None:
        return TFBType_ReferenceSet()

    @override
    def GetKind(self) -> int:
        return 0

    @override
    def GetInt(self, owner: ScriptReference) -> int:
        return self.GetCount()

    # --- end override

    def AssignOrdered(self, src: "ReferenceSet"):
        self.Assign(src, False)

    # --- end virtual

    def Clear(self):
        for e in self.data:
            e[1].ChangeRefCount(-1)

        self.sorted = True
        self.count = 0
        self.version += 1
        self.data.clear()

    def Sort(self):
        if self.sorted == True:
            return

        self.sorted = True
        self.data.sort(key=lambda e: e[0])

    def Insert(
        self, key: float, member: ScriptReference
    ) -> tuple[float, ScriptReference]:
        entry = (key, member)
        member.ChangeRefCount(1)

        if not self.data:  # noqa: SIM114
            self.data.append(entry)
        elif key == FLT_MAX or not (key < self.data[-1][0]):
            self.data.append(entry)
        elif key <= self.data[0][0]:
            self.data.insert(0, entry)
        else:
            if self.count > 2:
                self.sorted = False
            self.data.insert(1, entry)

        self.count += 1
        self.version += 1
        return entry

    def Assign(self, src: "ReferenceSet", shuffle: bool):
        if src == self:
            return

        self.Clear()

        if src.GetType() == TFBType_ReferenceSet():
            if not shuffle:
                src.Sort()

            for node in src.data:
                self.Insert(rand() if shuffle else FLT_MAX, node[1])
        else:
            # If src is not a set it will be the only element
            self.Insert(FLT_MAX, src)

    def GetCount(self):
        return self.count

    def Find(self, member: ScriptReference) -> tuple[float, ScriptReference] | None:
        for e in self.data:
            if e[1] is member:
                return e
        return None

    def RemoveNode(self, node: tuple[float, ScriptReference] | None) -> bool:
        if node is None:
            return False

        self.Sort()

        for i, e in enumerate(self.data):
            if e is node:
                del self.data[i]
                break

        self.count -= 1
        self.version += 1

        node[1].ChangeRefCount(-1)
        return True

    def Remove(self, member: ScriptReference) -> bool:
        return self.RemoveNode(self.Find(member))


_refSetType: ReferenceSet | None = None
_refSetTypeRegistered: bool = False


def TFBType_ReferenceSet() -> ReferenceSet:
    global _refSetType, _refSetTypeRegistered
    if _refSetType is None:
        _refSetType = ReferenceSet()
    if not _refSetTypeRegistered:
        _refSetTypeRegistered = True
        ReferenceSetRegHelper().Run()
    return _refSetType


class ReferenceSetRegHelper:
    def Run(self):
        from ..opcodes.setforeach import TFBType_SetForEach

        # SetFindSub
        TFBType_SetForEach.ResolveOrDeclareSymbol(TFBType_ReferenceSet(), None, None)
        # SetForEach
        # SetMembershipChange
        # SetMembershipCheck