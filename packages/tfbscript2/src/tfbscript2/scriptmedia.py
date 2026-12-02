from typing import override

from .scriptreference import ScriptReference


class ScriptMedia(ScriptReference):
    """Script type "media" (PS2 vtable 0x461fd8, PC vtable 0x5cca08, PC getter 0x43da40).

    Base type of sounds: ScriptSound.GetBaseType() returns TFBType_Media.
    "play media" / "stop media" read their operand as this type.
    """

    @override
    def GetName(self) -> str | None:
        return "media"

    @override
    def GetType(self) -> ScriptReference | None:
        return TFBType_Media

    # --- end override

    def Play(self, ref: ScriptReference | None):
        return

    def StopVoices(self, ref: ScriptReference | None):
        return

    # --- end virtual


TFBType_Media = ScriptMedia()
