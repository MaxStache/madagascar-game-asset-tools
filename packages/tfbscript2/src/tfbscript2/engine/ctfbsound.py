from ..scriptreference import ScriptReference
from .scriptbuddy import ScriptBuddy


class CTFBSound(ScriptBuddy):
    """Engine sound object (RWS::TFB::CTFBSound). MINIMIZED VERSION"""

    name: str
    volumePct: int  # attribute cmd 2, default 100
    pitchPct: int  # attribute cmd 3, default 100

    def __init__(self, name: str = "") -> None:
        from ..valuetypes.scriptsound import ScriptSound

        self.name = name
        self.volumePct = 100
        self.pitchPct = 100
        ScriptBuddy.__init__(self, ScriptSound())

    def Play(self, ref: ScriptReference | None):
        return

    def StopVoices(self, ref: ScriptReference | None):
        return
