from .scriptbuddy import ScriptBuddy
from .scriptreference import ScriptReference


class CTFBSound(ScriptBuddy):
    """Engine sound object (RWS::TFB::CTFBSound). Only the parts the script side reads.

    PS2 RTTI: CAttributeHandler@0, LinearAllocationPolicy@28, ScriptBuddy@32.
    The constructor creates the ScriptSound and links it (see ScriptBuddy).
    """

    name: str
    volumePct: int  # attribute cmd 2, default 100
    pitchPct: int  # attribute cmd 3, default 100

    def __init__(self, name: str = "") -> None:
        from .scriptsound import ScriptSound

        self.name = name
        self.volumePct = 100
        self.pitchPct = 100
        ScriptBuddy.__init__(self, ScriptSound())

    def Play(self, ref: ScriptReference | None):
        """Starts a voice for ref (PS2 0x167628, PC 0x418fb0). No audio here."""
        return

    def StopVoices(self, ref: ScriptReference | None):
        """Stops this sound's voices for ref (None = all). No audio here."""
        return
