class ExecuteBuddy:
    """Script-side half of the link between an engine object and its script object.

    PS2 RTTI: Script::ExecuteBuddy is a root class with no vtable. Its subclasses
    are ScriptSound (ScriptMedia@0, ExecuteBuddy@4) and ScriptCamera
    (ScriptReference@0, ExecuteBuddy@4).

    The engine side is Script::ScriptBuddy, which CTFBSound and CameraData
    inherit at offset 32 (0x1c on PC). The engine object allocates its script
    object in its constructor and stores it in its ScriptBuddy. It then points
    the script object's ExecuteBuddy back at that ScriptBuddy. In its destructor
    it clears that back pointer, then releases its reference to the script
    object (AdjustRefCount(-1)). Play/StopVoices get the CTFBSound from the
    link (buddy - 0x20 on PS2) and do nothing while it is None.

    The type prototypes (TFBType_Sound, TFBType_Camera) have no engine object,
    so their buddy stays None.

    m_refCount (+8) belongs to the subclasses, not to this class.
    """

    buddy: object | None  # ScriptBuddy*: the engine object (CTFBSound / CameraData), None once it is gone

    def __init__(self, buddy: object | None = None) -> None:
        self.buddy = buddy
