from typing import override
from ..scriptreference import ScriptReference
# from .. import globals as gs


class ScriptMessage(ScriptReference):
    # --- end values

    @override
    def GetName(self) -> str | None:
        return "message"

    @override
    def ChangeRefCount(self, delta: int) -> int:
        return -1

    @override
    def GetType(self) -> ScriptReference | None:
        return TFBType_ScriptMessage()

    @override
    def ResetStatics(self) -> None:
        # TODO: Implement
        return

    # --- end override


# region proto getters

_messageType: ScriptMessage | None = None
_messageTypeRegistered: bool = False


def TFBType_ScriptMessage() -> ScriptMessage:
    global _messageType, _messageTypeRegistered
    if _messageType is None:
        _messageType = ScriptMessage()
    if not _messageTypeRegistered:
        _messageTypeRegistered = True
        MessageRegHelper().Run()
    return _messageType


class MessageRegHelper:
    def Run(self):
        # TODO: from .messagecheck import TFBType_MessageCheck
        # TODO: from .messagesend import TFBType_MessageSend
        # TODO: TFBType_MessageCheck().ResolveOrDeclareSymbol(TFBType_ScriptMessage(), None, None)
        # TODO: TFBType_MessageSend().ResolveOrDeclareSymbol(TFBType_ScriptMessage(), None, None)

        # TODO: TFBType_ExposeSendersSet()
        # TODO: TFBType_ExposeHitActorMessage()
        # TODO: TFBType_ExposeHitWallMessage()
        # TODO: TFBType_ExposeHitTriggerMessage()
        # TODO: TFBType_ExposeWallNormalMessage()
        # TODO: TFBType_ExposeBounceNormalMessage()
        # TODO: TFBType_ExposeHitGroundMessage()
        # TODO: TFBType_ExposeLeftGroundMessage()
        # TODO: TFBType_ExposeJumpStartedMessage()
        # TODO: TFBType_ExposeActivateMessage()
        # TODO: TFBType_ExposeDeactivateMessage()
        # TODO: TFBType_ExposeDeathMessage()
        # TODO: TFBType_ExposeLedgeNearbyMessage()
        # TODO: TFBType_ExposeFootPrintMessage()
        pass


# endregion
