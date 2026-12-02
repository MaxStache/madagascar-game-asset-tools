from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from .executebuddy import ExecuteBuddy
    from .scriptreference import ScriptReference


class ScriptBuddy:
    """Engine-side half of the link between an engine object and its script object.

    PS2 RTTI: Script::ScriptBuddy is a root class with no vtable. CTFBSound and
    CameraData inherit it at offset 32. On PC it sits at +0x1c, because MSVC
    gives the empty LinearAllocationPolicy base no space.

    It holds the script object (ScriptSound / ScriptCamera). The script object's
    ExecuteBuddy points back here.

    Engine constructor (PS2 CTFBSound 0x166ee8, CameraData 0x147aa8; PC 0x418ee0, 0x41d7c0):
        script = new ScriptX; this.script = script; script.buddy = this; script.AdjustRefCount(1)
    Engine destructor (PS2 SLES 0x166c18, 0x147820; PC 0x4192d0, 0x41d430):
        this.script.buddy = 0; this.script.AdjustRefCount(-1)
    """

    script: "ScriptReference | None"  # the script object; an ExecuteBuddy subclass

    def __init__(self, script: "ScriptReference") -> None:
        self.script = script
        cast("ExecuteBuddy", script).buddy = self
        script.ChangeRefCount(1)

    def Release(self):
        """What the engine object's destructor does to its script object."""
        if self.script is None:
            return
        cast("ExecuteBuddy", self.script).buddy = None
        self.script.ChangeRefCount(-1)
        self.script = None
