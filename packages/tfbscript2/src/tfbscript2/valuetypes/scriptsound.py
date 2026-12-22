from typing import TYPE_CHECKING, cast, override

from ..scriptreference import ScriptReference
from .scriptmedia import ScriptMedia, TFBType_Media
from ..engine.executebuddy import ExecuteBuddy
from .intmeasurement import IntMeasurement
from .floatmeasurement import FloatMeasurement

from .. import globals as gs

if TYPE_CHECKING:
    from ..engine.ctfbsound import CTFBSound


g_envType: int = 0
g_envLevel: float = 0

def _GetSound(owner: ScriptReference) -> "CTFBSound | None":
    return cast("CTFBSound | None", cast(ExecuteBuddy, owner).buddy)


class ScriptSound(ScriptMedia, ExecuteBuddy):
    # region exposes
    class ExposeVolume(IntMeasurement):
        @override
        def GetName(self) -> str | None:
            return "volume"

        @override
        def GetMax(self) -> int:
            return 100

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            s = _GetSound(owner)
            return s.volumePct if s else 0

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            s = _GetSound(owner)
            if s:
                s.volumePct = value
                # TODO: game also updates the running voice's volume (value * 0.01)

    class ExposePitch(IntMeasurement):
        @override
        def GetName(self) -> str | None:
            return "pitch"

        @override
        def GetMax(self) -> int:
            return 500  # PC 0x43b2b0

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            s = _GetSound(owner)
            return s.pitchPct if s else 0

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            s = _GetSound(owner)
            if s:
                s.pitchPct = value
                # TODO: game also updates the running voice's pitch (max(value * 0.01, 0.01))

    class ExposePercentComplete(IntMeasurement):
        @override
        def GetName(self) -> str | None:
            return "percent complete"

        @override
        def GetKind(self) -> int:
            return 0

        @override
        def GetMax(self) -> int:
            return 100

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return 100  # no voice playing for this script -> 100

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            return

    class ExposeTimeRemaining(FloatMeasurement):
        @override
        def GetName(self) -> str | None:
            return "time remaining"

        @override
        def GetKind(self) -> int:
            return 0

        @override
        def GetFloat(self, owner: ScriptReference) -> float:
            return 0.0  # no voice playing for this script -> 0

        @override
        def SetFloat(self, value: float, owner: ScriptReference):
            return

    # endregion

    # region global exposes
    class ExposeStreamCount(IntMeasurement):
        @override
        def GetName(self) -> str | None:
            return "active stream count"

        @override
        def GetKind(self) -> int:
            return 0

        @override
        def GetMax(self) -> int:
            return 100

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return gs.TFB_SoundStreamCount

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            return

    class ExposeEffectsVolume(IntMeasurement):
        def __init__(self) -> None:
            self.ResolveOrDeclareSymbol(TFBType_Sound(), None, None)
            self.SetInt(100, self)

        @override
        def GetName(self) -> str | None:
            return "effects volume"

        @override
        def GetMax(self) -> int:
            return 100

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return gs.TFB_EffectsVolume

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            gs.TFB_EffectsVolume = value  # game also writes Settings\Options\Effect

    class ExposeMusicVolume(IntMeasurement):
        def __init__(self) -> None:
            self.ResolveOrDeclareSymbol(TFBType_Sound(), None, None)
            self.SetInt(100, self)

        @override
        def GetName(self) -> str | None:
            return "music volume"

        @override
        def GetMax(self) -> int:
            return 100

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return g_musicVolume

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            global g_musicVolume
            g_musicVolume = value  # game also writes Settings\Options\Music

    class ExposeEnvironmentType(IntMeasurement):
        def __init__(self) -> None:
            self.ResolveOrDeclareSymbol(TFBType_Sound(), None, None)

        @override
        def GetName(self) -> str | None:
            return "environment reverb type"

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return g_envType

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            global g_envType
            g_envType = value  # game also calls SetEnvironment(type, level)

    class ExposeEnvironmentLevel(IntMeasurement):
        def __init__(self) -> None:
            self.ResolveOrDeclareSymbol(TFBType_Sound(), None, None)

        @override
        def GetName(self) -> str | None:
            return "environment reverb level"

        @override
        def GetMax(self) -> int:
            return 100

        @override
        def GetInt(self, owner: ScriptReference) -> int:
            return int(g_envLevel * 100.0)

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            global g_envLevel
            g_envLevel = (
                min(value, 100) * 0.01
            )  # game also calls SetEnvironment(type, level)

    # endregion

    refCount: int

    def __init__(self, buddy: object | None = None) -> None:
        ExecuteBuddy.__init__(self, buddy)
        self.refCount = 0

    @override
    def GetName(self) -> str | None:
        return "sound"

    @override
    def ChangeRefCount(self, delta: int) -> int:
        self.refCount += delta
        if self.refCount != 0:
            return self.refCount
        return 0

    @override
    def GetType(self) -> ScriptReference | None:
        return TFBType_Sound()

    @override
    def GetBaseType(self) -> ScriptReference | None:
        return TFBType_Media

    @override
    def GetExposesOverride(self) -> list[type[ScriptReference]]:
        return [
            ScriptSound.ExposeVolume,
            ScriptSound.ExposePitch,
            ScriptSound.ExposePercentComplete,
            ScriptSound.ExposeTimeRemaining,
        ]

    @override
    def Play(self, ref: ScriptReference | None):
        s = _GetSound(self)
        if s is not None:
            s.Play(ref)

    @override
    def StopVoices(self, ref: ScriptReference | None):
        s = _GetSound(self)
        if s is not None:
            s.StopVoices(ref)

    # --- end override


class SoundAllSetProto(ScriptSound):
    @override
    def GetKind(self) -> int:
        return 0

    @override
    def GetExposesOverride(self) -> list[type[ScriptReference]]:
        return []


# region proto getters

_soundType: ScriptSound | None = None
_soundTypeRegistered: bool = False


def TFBType_Sound() -> ScriptSound:
    global _soundType, _soundTypeRegistered
    if _soundType is None:
        _soundType = ScriptSound()
    if not _soundTypeRegistered:
        _soundTypeRegistered = True
        SoundRegHelper().Run()
    return _soundType


_soundAllSetProto: SoundAllSetProto | None = None
def ScriptSound_AllSetProto() -> SoundAllSetProto:
    global _soundAllSetProto
    if _soundAllSetProto is None:
        _soundAllSetProto = SoundAllSetProto()
    return _soundAllSetProto


_streamCount: "ScriptSound.ExposeStreamCount | None" = None
def TFBMember_Sound_StreamCount() -> "ScriptSound.ExposeStreamCount":
    global _streamCount
    if _streamCount is None:
        _streamCount = ScriptSound.ExposeStreamCount()
    return _streamCount


_effectsVolume: "ScriptSound.ExposeEffectsVolume | None" = None
def ScriptSound_GetEffectsVolume() -> int:
    global _effectsVolume
    if _effectsVolume is None:
        _effectsVolume = ScriptSound.ExposeEffectsVolume()
    return _effectsVolume.GetInt(_effectsVolume)


_musicVolume: "ScriptSound.ExposeMusicVolume | None" = None
def ScriptSound_GetMusicVolume() -> int:
    global _musicVolume
    if _musicVolume is None:
        _musicVolume = ScriptSound.ExposeMusicVolume()
    return _musicVolume.GetInt(_musicVolume)


_envType: "ScriptSound.ExposeEnvironmentType | None" = None
def ScriptSound_GetEnvironmentType() -> int:
    global _envType
    if _envType is None:
        _envType = ScriptSound.ExposeEnvironmentType()
    return _envType.GetInt(_envType)


_envLevel: "ScriptSound.ExposeEnvironmentLevel | None" = None
def ScriptSound_GetEnvironmentLevel() -> int:
    global _envLevel
    if _envLevel is None:
        _envLevel = ScriptSound.ExposeEnvironmentLevel()
    return _envLevel.GetInt(_envLevel)


class SoundRegHelper:
    def Run(self):
        from ..opcodes.mediaplay import TFBType_MediaPlay
        from ..opcodes.mediastop import TFBType_MediaStop

        ScriptSound_AllSetProto().ResolveOrDeclareSymbol(TFBType_Sound(), " ALL ", None)
        TFBMember_Sound_StreamCount().ResolveOrDeclareSymbol(
            TFBType_Sound(), None, None
        )
        ScriptSound_GetEnvironmentType()
        ScriptSound_GetEnvironmentLevel()
        TFBType_MediaPlay.ResolveOrDeclareSymbol(TFBType_Sound(), None, None)
        TFBType_MediaStop.ResolveOrDeclareSymbol(TFBType_Sound(), None, None)


# endregion
