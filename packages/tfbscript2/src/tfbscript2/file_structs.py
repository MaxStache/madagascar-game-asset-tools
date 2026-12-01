from dataclasses import dataclass

@dataclass
class FileScriptRef:
    sub: int = 0  # bits 5-0
    scope: int = 0  # bits 7-6
    member: int = 0  # bits 13-8
    index: int = 0  # bits 31-14

    @classmethod
    def from_word(cls, word: int) -> "FileScriptRef":
        return cls(
            sub=word & 0x3F,
            scope=(word >> 6) & 0x3,
            member=(word >> 8) & 0x3F,
            index=(word >> 14) & 0x3FFFF,
        )

    def to_word(self) -> int:
        return (
            (self.index & 0x3FFFF) << 14
            | (self.member & 0x3F) << 8
            | (self.scope & 0x3) << 6
            | (self.sub & 0x3F)
        )
