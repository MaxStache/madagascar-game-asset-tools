from dataclasses import dataclass, field
import struct
from typing import cast, override

from madformats.lib.rw_basics import RWColor32, RwV3d
from ..valuetypes.colormeasurement import TFBType_ColorMeasurement

from ..util import require
from .anglemeasurement import TFBType_AngleMeasurement
from .valueinterface import ValueInterface
from .intmeasurement import TFBType_IntMeasurement
from .positionmeasurement import PositionMeasurement, TFBType_PositionMeasurement
from ..scriptreference import ScriptReference
from ..typecheck import TFBIsTypeOf


@dataclass
class UserReference_array:
    data: list[int | bool | float] = field(default_factory=list)
    index: int = field(default=0)


class UserReference_value:
    mem: bytearray
    list: UserReference_array

    def __init__(self, size=12) -> None:
        self.mem = bytearray(size)
        self.array = UserReference_array()

    @property
    def i(self) -> int:
        return struct.unpack_from("<i", self.mem)[0]

    @i.setter
    def i(self, v: int):
        struct.pack_into("<I", self.mem, 0, v & 0xFFFFFFFF)

    @property
    def f(self) -> float:
        return struct.unpack_from("<f", self.mem)[0]

    @f.setter
    def f(self, v: float):
        struct.pack_into("<f", self.mem, 0, v)

    @property
    def vec(self) -> RwV3d:
        return RwV3d(*struct.unpack_from("<3f", self.mem))

    @vec.setter
    def vec(self, v: RwV3d):
        struct.pack_into("<3f", self.mem, 0, v.x, v.y, v.z)

    @property
    def rgba(self) -> RWColor32:
        return RWColor32(*self.mem[0:4])

    @rgba.setter
    def rgba(self, c: RWColor32):
        self.mem[0:4] = bytes((c.r & 0xFF, c.g & 0xFF, c.b & 0xFF, c.a & 0xFF))


# @dataclass
# class UserReference_value:
#    array: UserReference_array = field(default_factory=UserReference_array)
#    i: int = field(default=0)
#    f: float = field(default=0)
#    vec: RwV3d = field(default_factory=RwV3d)
#    rgba: RWColor32 = field(default_factory=RWColor32)


class UserReference(PositionMeasurement):
    refCount: int
    name: str
    baseType: ScriptReference
    referent: ScriptReference | None = None
    arrayCount: int
    valueType: int
    value: UserReference_value

    def __init__(
        self,
        name: str,
        type: ScriptReference | None,
        owner: ScriptReference | None,
        arrayCount: int,
    ) -> None:
        self.refCount = 0
        self.name = name
        self.baseType = require(type)
        self.arrayCount = arrayCount
        self.value = UserReference_value()
        self.value.array.data = []
        self.referent = None
        self.valueType = 0
        self.value.array.index = 0

        if owner is not None:
            self.ResolveOrDeclareSymbol(owner, name, type)

        numeric = False
        if self.baseType.GetType() in [
            TFBType_IntMeasurement,
            TFBType_AngleMeasurement,
            # TODO: TwoD measurement
            TFBType_ColorMeasurement,
            # TFBType_TwoDMeasurement,
            TFBType_PositionMeasurement,
        ]:
            numeric = True

        if numeric or self.arrayCount != 0:
            self.referent = self

            if numeric:
                self.valueType = cast(ValueInterface, self.baseType).GetValueType()

            if self.arrayCount != 0:
                self.value.array.data = [0] * self.arrayCount

        super().__init__()

    # --- end data
    @override
    def GetName(self) -> str:
        return self.name

    @override
    def GetTypeName(self) -> str:
        return "user"

    @override
    def ChangeRefCount(self, delta: int) -> int:
        self.refCount += delta

        if self.refCount == 0:
            return 0

        return self.refCount

    @override
    def GetType(self) -> ScriptReference | None:
        return TFBType_UserReference

    @override
    def GetBaseType(self) -> ScriptReference | None:
        return self.baseType

    @override
    def GetKind(self) -> int:
        if self.referent == self and not TFBIsTypeOf(
            self.GetBaseType(), TFBType_PositionMeasurement
        ):
            return 2

        baseType = self.GetBaseType()
        assert baseType
        return baseType.GetKind()

    @override
    def GetExposesOverride(self) -> list[type[ScriptReference]]:
        return require(self.GetBaseType()).GetExposesOverride()

    @override
    def GetExposes(self) -> list[ScriptReference]:
        return require(self.GetBaseType()).GetExposes()

    @override
    def SetReferent(
        self, newReferent: ScriptReference | None, owner: ScriptReference | None
    ):
        if self.referent != None:
            self.referent.ChangeRefCount(-1)
            self.referent = None

        if newReferent != None:
            match = TFBIsTypeOf(newReferent, TFBType_PositionMeasurement)
            if match:
                newReferent = cast(PositionMeasurement, newReferent)
                self.valueType = 0x10

                pos = newReferent.GetVector(newReferent if owner is None else owner)
                self.value.vec = pos

                if 0 < match:
                    return

            self.referent = newReferent
            newReferent.ChangeRefCount(1)

    @override
    def Deref(self, owner: ScriptReference, flag: int) -> ScriptReference | None:
        if flag == 0:
            return self.referent
        return self

    @override
    def GetMax(self) -> int:
        base = self.GetBaseType()
        assert base
        return cast(ValueInterface, base).GetMax()

    @override
    def GetValueType(self) -> int:
        return self.valueType

    @override
    def GetInt(self, owner: ScriptReference) -> int:
        if TFBIsTypeOf(self.GetBaseType(), TFBType_PositionMeasurement) == 0:
            if self.arrayCount == 0:
                if self.valueType != 0x10:
                    return self.value.i
                else:
                    return int(self.value.f)
            else:
                if self.arrayCount <= self.value.array.index:
                    return 0

                if self.GetMax() == 1:
                    return 1 if self.value.array.data[self.value.array.index] else 0  # type: ignore

                if self.valueType != 0x10:
                    return self.value.array.data[self.value.array.index]  # type: ignore
                else:
                    return int(self.value.array.data[self.value.array.index])  # type: ignore
        else:
            return int(self.GetFloat(owner))

    @override
    def GetFloat(self, owner: ScriptReference) -> float:
        if TFBIsTypeOf(self.GetBaseType(), TFBType_PositionMeasurement) == 0:
            if self.arrayCount == 0:
                if self.valueType == 0x10:
                    return self.value.f
                else:
                    return float(self.value.i)

            elif self.value.array.index < self.arrayCount:
                if self.GetMax() == 1:
                    return 1.0 if self.value.array.data[self.value.array.index] else 0.0  # type: ignore

                if self.valueType == 0x10:
                    return self.value.array.data[self.value.array.index]  # type: ignore

                else:
                    return float(self.value.array.data[self.value.array.index])  # type: ignore

            else:
                return 0
        else:
            return super().GetFloat(owner)

    @override
    def SetInt(self, value: int, owner: ScriptReference):
        if self.arrayCount == 0:
            if self.valueType == 0x10:
                self.valueType = 0x00
            self.value.i = value
        elif self.value.array.index < self.arrayCount:
            if self.GetMax() == 1:
                self.value.array.data[self.value.array.index] = 1 if value else 0
            else:
                self.value.array.data[self.value.array.index] = value

    @override
    def SetFloat(self, value: float, owner: ScriptReference):
        if self.arrayCount == 0:
            self.value.f = value
            self.valueType = 0x10

        elif self.value.array.index < self.arrayCount:
            if self.GetMax() == 1:
                self.value.array.data[self.value.array.index] = 1 if value else 0
            else:
                self.value.array.data[self.value.array.index] = value

    @override
    def GetVector(self, owner: ScriptReference) -> RwV3d:
        return self.value.vec

    @override
    def SetVector(self, vector: RwV3d, owner: ScriptReference):
        self.value.vec = vector

    # --- end override


TFBType_UserReference = UserReference("user", TFBType_IntMeasurement, None, 0)
