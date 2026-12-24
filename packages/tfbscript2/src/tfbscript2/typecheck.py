from .scriptreference import ScriptReference


def TFBIsTypeOf(obj: ScriptReference | None, _type: ScriptReference) -> int:
    from .valuetypes.intmeasurement import TFBType_IntMeasurement
    from .valuetypes.referenceset import TFBType_ReferenceSet

    assert obj

    want = _type.GetType()

    if obj.GetType() == TFBType_ReferenceSet():
        if want == TFBType_ReferenceSet():
            return 1
        obj = TFBType_IntMeasurement

    result = 1
    while True:
        assert obj

        if obj.GetType() == want:
            return result
        result = -1
        obj = obj.GetBaseType()
        if obj is None:
            return 0
