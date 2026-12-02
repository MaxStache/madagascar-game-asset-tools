from typing import TYPE_CHECKING, cast, override

from .scriptreference import ScriptReference
from .scriptmedia import ScriptMedia, TFBType_Media
from .executebuddy import ExecuteBuddy
from .intmeasurement import IntMeasurement
from .floatmeasurement import FloatMeasurement

if TYPE_CHECKING:
    from .ctfbsound import CTFBSound


# Audio settings the global exposes read and write
g_soundStreamCount: int = 0
g_effectsVolume: int = 0
g_musicVolume: int = 0
g_envType: int = 0
g_envLevel: float = 0.0


def _GetSound(owner: ScriptReference) -> "CTFBSound | None":
    """ScriptSoundObj::GetSound: the CTFBSound behind a sound script object
    (ExecuteBuddy link; buddy - 0x20 on PS2, - 0x1c on PC)."""
    return cast("CTFBSound | None", cast(ExecuteBuddy, owner).buddy)


class ScriptSound(ScriptMedia, ExecuteBuddy):
    """Script type "sound" (PS2 RTTI: ScriptMedia@0, ExecuteBuddy@4; 12 bytes).

    PS2 vtable 0x4739a0, PC vtable 0x5cca48 (zoosters: ScriptSoundObj).
    Layout: +0 vptr, +4 ExecuteBuddy link to the CTFBSound, +8 refCount.
    """

    # region Per-sound exposes (owner = the ScriptSound)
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

    # region Global exposes (audio settings)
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
            return g_soundStreamCount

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
            return g_effectsVolume

        @override
        def SetInt(self, value: int, owner: ScriptReference):
            global g_effectsVolume
            g_effectsVolume = value  # game also writes Settings\Options\Effect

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
            g_envLevel = min(value, 100) * 0.01  # game also calls SetEnvironment(type, level)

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
        # last reference: the game deletes the object unless it is the type prototype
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
        """slot 11 (PS2 0x1691c0, PC 0x419150)"""
        s = _GetSound(self)
        if s is not None:
            s.Play(ref)

    @override
    def StopVoices(self, ref: ScriptReference | None):
        """slot 12 (PS2 0x169208, PC 0x419240)"""
        s = _GetSound(self)
        if s is not None:
            s.StopVoices(ref)

    # --- end override


class SoundAllSetProto(ScriptSound):
    """The " ALL ::sound" set prototype (PC getter 0x43e120, zoosters SoundProtoW)."""

    @override
    def GetKind(self) -> int:
        return 0

    @override
    def GetExposesOverride(self) -> list[type[ScriptReference]]:
        return []


# region Prototype getters

_soundProto: ScriptSound | None = None
_soundRegistered: bool = False


def TFBType_Sound() -> ScriptSound:
    """PS2 0x13df08, PC 0x43db70. The first call also registers the sound globals."""
    global _soundProto, _soundRegistered
    if _soundProto is None:
        _soundProto = ScriptSound()
    if not _soundRegistered:
        _soundRegistered = True
        SoundRegHelper().Run()
    return _soundProto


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
    """PC 0x43dee0 (FUN_0043dee0 in TypeRegistryInit)"""
    global _effectsVolume
    if _effectsVolume is None:
        _effectsVolume = ScriptSound.ExposeEffectsVolume()
    return _effectsVolume.GetInt(_effectsVolume)


_musicVolume: "ScriptSound.ExposeMusicVolume | None" = None


def ScriptSound_GetMusicVolume() -> int:
    """PC 0x43df50 (FUN_0043df50 in TypeRegistryInit)"""
    global _musicVolume
    if _musicVolume is None:
        _musicVolume = ScriptSound.ExposeMusicVolume()
    return _musicVolume.GetInt(_musicVolume)


_envType: "ScriptSound.ExposeEnvironmentType | None" = None


def ScriptSound_GetEnvironmentType() -> int:
    """PC 0x43dfc0"""
    global _envType
    if _envType is None:
        _envType = ScriptSound.ExposeEnvironmentType()
    return _envType.GetInt(_envType)


_envLevel: "ScriptSound.ExposeEnvironmentLevel | None" = None


def ScriptSound_GetEnvironmentLevel() -> int:
    """PC 0x43e030"""
    global _envLevel
    if _envLevel is None:
        _envLevel = ScriptSound.ExposeEnvironmentLevel()
    return _envLevel.GetInt(_envLevel)


class SoundRegHelper:
    """PC 0x43e1b0: declares the sound globals, in this order."""

    def Run(self):
        ScriptSound_AllSetProto().ResolveOrDeclareSymbol(TFBType_Sound(), " ALL ", None)
        TFBMember_Sound_StreamCount().ResolveOrDeclareSymbol(TFBType_Sound(), None, None)
        ScriptSound_GetEnvironmentType()
        ScriptSound_GetEnvironmentLevel()
        # TODO: MediaPlay / MediaStop op prototypes ("play media" / "stop media"), not ported yet
        # OpProto_MediaPlay().ResolveOrDeclareSymbol(TFBType_Sound(), None, None)
        # OpProto_MediaStop().ResolveOrDeclareSymbol(TFBType_Sound(), None, None)

# endregion
