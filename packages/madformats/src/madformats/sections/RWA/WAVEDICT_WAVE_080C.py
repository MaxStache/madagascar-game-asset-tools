import io
from dataclasses import dataclass, field
from typing import override

from madformats.lib.parser import Parser
from madformats.lib.rw.chunk import RWHeader, expect_chunk_type_or_raise
from madformats.lib.rw.section import RW_Section
from madformats.lib.writer import write_u32
from madformats.lib.rwConstants import RWSectionType
from madformats.sections.RWA.WAVE_0802 import RWA_Wave


@dataclass
class RW_WaveDict_Wave(RW_Section):
    header: RWHeader = field(default_factory=RWHeader)

    total_subsongs: int = 0

    streams: list[RWA_Wave] = field(default_factory=list)

    @classmethod
    @override
    def read(
        cls, parser: Parser, parent: RW_Section | None = None
    ) -> "RW_WaveDict_Wave":
        wave = cls()
        wave.header = RWHeader.read(parser)
        expect_chunk_type_or_raise(
            wave.header,
            RWSectionType.rwaID_WAVEDICT_WAVE.value,
            "RW_WaveDict_Wave chunk type",
        )

        wave.total_subsongs = parser.readUint32()

        wave.streams = []
        for _i in range(wave.total_subsongs):
            subsong = RWA_Wave.read(parser, parent=wave)
            wave.streams.append(subsong)

        return wave

    @override
    def write(self, f, stamp, parent: RW_Section | None = None):
        buf = io.BytesIO()

        # The count prefix drives the reader's loop, so derive it from the list
        # rather than trusting a `total_subsongs` left stale by an add/remove.
        self.total_subsongs = len(self.streams)
        write_u32(buf, self.total_subsongs)

        for subsong in self.streams:
            subsong.write(buf, stamp, parent=self)

        payload = buf.getvalue()
        rw_header = RWHeader(
            type=RWSectionType.rwaID_WAVEDICT_WAVE.value,
            size=len(payload),
            library_id_stamp=stamp,
        )
        f.write(rw_header.pack())
        f.write(payload)

    @override
    def __repr__(self):
        return f"RW_WaveDict_Wave(total_subsongs={self.total_subsongs})"
