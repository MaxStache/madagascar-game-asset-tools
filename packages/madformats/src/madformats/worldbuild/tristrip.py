"""Triangle strips for RW_BinMeshPlugin meshes.

Strip convention (verified against every shipped BSP): triangle ``i`` of a
strip is ``(s[i], s[i+1], s[i+2])`` for even ``i`` and ``(s[i+1], s[i], s[i+2])``
for odd ``i``; triangles with a repeated index are skipped. Separate strips
are joined into one index list with degenerate triangles, keeping parity so
every real triangle keeps its winding.

This is a greedy stripper, not a port of RW's tunnelling stripper in
rwsrc world/bameshop.c: the engine only needs valid strips.
"""

from collections import defaultdict
from collections.abc import Sequence

Tri = tuple[int, int, int]


def _degenerate(t: Tri) -> bool:
    return t[0] == t[1] or t[1] == t[2] or t[0] == t[2]


def decode_strip(strip: Sequence[int]) -> list[Tri]:
    """Strip indices -> oriented triangles (degenerates dropped)."""
    out: list[Tri] = []
    for i in range(len(strip) - 2):
        a, b, c = strip[i], strip[i + 1], strip[i + 2]
        if a == b or b == c or a == c:
            continue
        out.append((a, b, c) if i % 2 == 0 else (b, a, c))
    return out


def canonical(t: Tri) -> Tri:
    """Rotation-invariant (winding-preserving) form of a triangle."""
    a, b, c = t
    return min((a, b, c), (b, c, a), (c, a, b))


def stripify(tris: Sequence[Tri]) -> list[int]:
    """Oriented triangles -> one joined strip. Degenerate triangles are dropped."""
    tris = [tuple(t) for t in tris if not _degenerate(tuple(t))]  # type: ignore[misc]
    n = len(tris)
    if n == 0:
        return []

    # directed edge (u, v) -> [(tri, third vertex)]
    edges: dict[tuple[int, int], list[tuple[int, int]]] = defaultdict(list)
    for ti, (a, b, c) in enumerate(tris):
        edges[(a, b)].append((ti, c))
        edges[(b, c)].append((ti, a))
        edges[(c, a)].append((ti, b))

    # Start from triangles with few neighbours: they are hardest to reach.
    def neighbours(ti: int) -> int:
        a, b, c = tris[ti]
        return sum(
            1
            for e in ((b, a), (c, b), (a, c))
            for tj, _ in edges.get(e, ())
            if tj != ti
        )

    start_order = sorted(range(n), key=neighbours)
    used = bytearray(n)

    def walk(first: Tri, ti: int, mark: bool) -> list[int]:
        strip = list(first)
        taken = {ti}
        while True:
            i = len(strip) - 2  # index the next triangle will get
            p, q = strip[-2], strip[-1]
            edge = (p, q) if i % 2 == 0 else (q, p)
            nxt = None
            for tj, third in edges.get(edge, ()):
                if not used[tj] and tj not in taken:
                    nxt = (tj, third)
                    break
            if nxt is None:
                break
            taken.add(nxt[0])
            strip.append(nxt[1])
        if mark:
            for tj in taken:
                used[tj] = 1
        return strip

    strips: list[list[int]] = []
    for ti in start_order:
        if used[ti]:
            continue
        a, b, c = tris[ti]
        best: list[int] | None = None
        best_first: Tri = (a, b, c)
        for first in ((a, b, c), (b, c, a), (c, a, b)):
            s = walk(first, ti, mark=False)
            if best is None or len(s) > len(best):
                best, best_first = s, first
        strips.append(walk(best_first, ti, mark=True))

    return join_strips(strips)


def join_strips(strips: Sequence[Sequence[int]]) -> list[int]:
    out: list[int] = []
    for s in strips:
        if not s:
            continue
        if out:
            out.append(out[-1])
            out.append(s[0])
            # the next strip's first triangle must start on an even index
            if len(out) % 2 == 1:
                out.append(s[0])
        out.extend(s)
    return out
