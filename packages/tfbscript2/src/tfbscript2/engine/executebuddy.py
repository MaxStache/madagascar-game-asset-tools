class ExecuteBuddy:
    buddy: object | None  # ScriptBuddy*: the engine object

    def __init__(self, buddy: object | None = None) -> None:
        self.buddy = buddy
