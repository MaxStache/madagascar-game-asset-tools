from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from .executebuddy import ExecuteBuddy
    from ..scriptreference import ScriptReference


class ScriptBuddy:
    script: "ScriptReference | None"  # the script object; an ExecuteBuddy subclass

    def __init__(self, script: "ScriptReference") -> None:
        self.script = script
        cast("ExecuteBuddy", script).buddy = self
        script.ChangeRefCount(1)

    def Release(self):
        if self.script is None:
            return
        cast("ExecuteBuddy", self.script).buddy = None
        self.script.ChangeRefCount(-1)
        self.script = None
