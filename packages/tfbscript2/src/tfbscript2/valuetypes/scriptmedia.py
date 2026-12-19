from typing import override

from ..scriptreference import ScriptReference


class ScriptMedia(ScriptReference):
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
