"""Add triangles where the edge of a brush stroke needs them.

The game stores the opacity of a texture layer per vertex, so on big triangles a painted
edge turns into large jagged shapes. This splits triangles only where the fade cannot be
shown with the vertices there are: the inside of a stroke and the ground around it stay
as they are.

Triangles are always halved at their longest edge, and both sides of an edge are split
together, over layer copies and over objects: no thin slivers and no gaps."""

import numpy as np

from . import ground

# quality -> (shortest edge that is split, in brush sizes; error of the opacity allowed)
QUALITY = {"LOW": (0.7, 0.25), "MEDIUM": (0.45, 0.15), "HIGH": (0.25, 0.08)}
MOST = 20000  # triangles one stroke may add
PASSES = 40

_grid = [(i, j, 4 - i - j) for i in range(5) for j in range(5 - i)]
SAMPLES = np.array(_grid, np.float64) / 4  # points of a triangle, as shares of its corners


def _point_distance(p, tri):
    """Distance of one point to each triangle."""
    out = np.full(len(tri), np.inf)
    inside = np.ones(len(tri), bool)
    normal = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    normal /= np.maximum(np.linalg.norm(normal, axis=1), 1e-20)[:, None]
    for i in range(3):
        a, b = tri[:, i], tri[:, (i + 1) % 3]
        ab, ap = b - a, p - a
        t = np.clip((ap * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-20), 0, 1)
        out = np.minimum(out, np.linalg.norm(ap - t[:, None] * ab, axis=1))
        inside &= (np.cross(ab, ap) * normal).sum(1) >= 0
    flat = np.abs(((p - tri[:, 0]) * normal).sum(1))
    return np.where(inside, flat, out)


def _needs(tri, alpha, change, stroke, longest):
    """Triangles that cannot show the stroke. ``alpha``: opacity now, per corner.
    ``change``: how different the new colour is, per corner."""
    from . import paint

    radius, (shortest, error) = stroke["radius"], QUALITY[stroke["quality"]]
    can = longest > shortest * radius
    out = np.zeros(len(tri), bool)
    normal = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    normal /= np.maximum(np.linalg.norm(normal, axis=1), 1e-20)[:, None]
    low, high = tri.min(axis=1) - radius, tri.max(axis=1) + radius
    points = np.einsum("sc,ncx->nsx", SAMPLES, tri)
    weight = np.zeros(points.shape[:2])
    big = can & (longest > 1.5 * radius)  # the brush may fit between the samples
    for a, b, n in stroke["dabs"]:
        near = can & (np.minimum(a, b) <= high).all(1) & (np.maximum(a, b) >= low).all(1)
        near = np.nonzero(near & (np.abs(normal @ n) > paint.FACING))[0]
        if not len(near):
            continue
        d = paint._distance(points[near].reshape(-1, 3), a, b).reshape(len(near), -1)
        weight[near] = np.maximum(weight[near], paint._falloff(d / radius) * stroke["strength"])
        check = near[big[near] & ~out[near]]
        for p in (a, (a + b) / 2, b):
            if len(check):
                hit = _point_distance(p, tri[check]) < 0.75 * radius
                out[check[hit]] = True
    corner = [int(np.nonzero(SAMPLES[:, c] == 1)[0][0]) for c in range(3)]
    now = alpha @ SAMPLES.T
    new = now + (1 - now) * weight if stroke["show"] else now * (1 - weight)
    wrong = np.abs(new - new[:, corner] @ SAMPLES.T).max(axis=1)
    if stroke["show"]:  # a new colour on top of the old one
        mixed = np.abs(weight - weight[:, corner] @ SAMPLES.T) * now * (change @ SAMPLES.T)
        wrong = np.maximum(wrong, mixed.max(axis=1))
    visible = now.max(axis=1) > 0 if not stroke["show"] else True
    return can & visible & (out | (wrong > error))


class _Soup:
    """The triangles of all objects. Edges and places are numbered across objects and
    layer copies, vertices are not."""

    def __init__(self, objects):
        """``objects``: (mesh, world positions per vertex, faces to look at, opacity and
        colour change per corner) each."""
        parts = {k: [] for k in ("vert", "loop", "face", "look", "alpha", "change", "obj")}
        self.meshes, pos, first = [], [], 0
        for i, (me, world, look, alpha, change) in enumerate(objects):
            me.calc_loop_triangles()
            loops = ground._get(me.loop_triangles, "loops", 3)
            face = ground._get(me.loop_triangles, "polygon_index")
            corner = ground._get(me.loops, "vertex_index")
            parts["vert"].append(corner[loops].astype(np.int64) + first)
            parts["loop"].append(loops)
            parts["face"].append(face)
            parts["look"].append(look[face])
            parts["alpha"].append(alpha[loops])
            parts["change"].append(change[loops])
            parts["obj"].append(np.full(len(face), i))
            self.meshes.append((me, first, len(world)))
            pos.append(world)
            first += len(world)
        for k, v in parts.items():
            setattr(self, k, np.concatenate(v))
        pos = np.concatenate(pos)
        _, at, place = np.unique(
            np.round(pos, 4) + 0.0, axis=0, return_index=True, return_inverse=True
        )
        self.pos = pos[at].astype(np.float64)
        self.place = place.reshape(-1)[self.vert]
        self.bary = np.tile(np.eye(3), (len(self.vert), 1, 1))
        self.old = np.ones(len(self.vert), bool)
        self.vertices = first
        self.pairs = []  # new vertices of every pass: between these two
        self.length = np.zeros(0)
        self.edge = self.number(self.place, np.roll(self.place, -1, axis=1))

    def number(self, a, b):
        """Numbers for new edges between places."""
        n = len(self.pos)
        key = np.minimum(a, b).astype(np.int64) * n + np.maximum(a, b)
        keys, which = np.unique(key, return_inverse=True)
        first = len(self.length)
        d = np.linalg.norm(self.pos[keys // n] - self.pos[keys % n], axis=1)
        self.length = np.concatenate([self.length, d])
        return which.reshape(a.shape) + first

    def longest(self, tris):
        """Side of the longest edge. Equal ones: the same for every copy."""
        edge = self.edge[tris]
        length = self.length[edge]
        return np.where(length == length.max(axis=1)[:, None], edge, -1).argmax(axis=1)

    def split(self, wanted) -> None:
        """Halve these triangles at the longest edge, and what that needs around them."""
        side = self.longest(slice(None))
        top = self.edge[np.arange(len(side)), side]
        mark = np.zeros(len(self.length), bool)
        mark[top[wanted]] = True
        while True:
            cut = mark[self.edge].any(axis=1)
            if mark[top[cut]].all():
                break
            mark[top[cut]] = True
        cut = np.nonzero(cut)[0]
        turn = (side[cut][:, None] + np.arange(3)) % 3  # the longest edge comes first
        rows = cut[:, None]
        vert, place, edge = self.vert[rows, turn], self.place[rows, turn], self.edge[rows, turn]
        bary = self.bary[rows, turn]
        alpha, change = self.alpha[rows, turn], self.change[rows, turn]
        hit = mark[edge]

        # new places and vertices in the middle of the marked edges
        number = np.cumsum(mark) - 1 + len(self.pos)
        ends = np.zeros((int(mark.sum()), 3))
        nexts = np.roll(place, -1, axis=1)
        ends[number[edge[hit]] - len(self.pos)] = (self.pos[place[hit]] + self.pos[nexts[hit]]) / 2
        mid_place = number[edge]
        self.pos = np.concatenate([self.pos, ends])
        a, b = vert, np.roll(vert, -1, axis=1)
        key = np.minimum(a, b) * self.vertices + np.maximum(a, b)
        keys, which = np.unique(key[hit], return_inverse=True)
        mid_vert = np.zeros_like(vert)
        mid_vert[hit] = self.vertices + which.reshape(-1)
        self.pairs.append((keys // self.vertices, keys % self.vertices))
        self.vertices += len(keys)

        def six(values, middle):
            """Values of the three corners and of the middles of the three edges."""
            return np.concatenate([values, middle], axis=1)

        def mean(values):
            return six(values, (values + np.roll(values, -1, axis=1)) / 2)

        data = {
            "vert": six(vert, mid_vert),
            "place": six(place, mid_place),
            "bary": mean(bary),
            "alpha": mean(alpha),
            "change": mean(change),
        }
        # corners 0 1 2, middles 3 (of 0-1, always there), 4 (of 1-2), 5 (of 2-0)
        plans = (
            ((0, 3, 2), ~hit[:, 2]),
            ((0, 3, 5), hit[:, 2]),
            ((3, 2, 5), hit[:, 2]),
            ((3, 1, 2), ~hit[:, 1]),
            ((3, 1, 4), hit[:, 1]),
            ((3, 4, 2), hit[:, 1]),
        )
        rest = np.ones(len(self.vert), bool)
        rest[cut] = False
        parent = np.concatenate([np.nonzero(use)[0] for _, use in plans])
        for name, values in data.items():
            new = np.concatenate([values[use][:, list(c)] for c, use in plans])
            setattr(self, name, np.concatenate([getattr(self, name)[rest], new]))
        self.fresh = np.arange(len(self.vert)) >= rest.sum()
        for name in ("loop", "face", "look", "obj"):
            values = getattr(self, name)
            setattr(self, name, np.concatenate([values[rest], values[cut[parent]]]))
        self.old = np.concatenate([self.old[rest], np.zeros(len(parent), bool)])
        # edges that were not cut keep their number
        place = self.place[self.fresh]
        a, b = place, np.roll(place, -1, axis=1)
        new = self.number(a, b)
        kept = {}
        for plan, use in plans:
            for i in range(3):
                pair = (plan[i], plan[(i + 1) % 3])
                if pair in ((0, 1), (1, 2), (2, 0)):
                    kept[plan, i] = edge[use, pair[0]]
        start = 0
        for plan, use in plans:
            n = int(use.sum())
            for i in range(3):
                if (plan, i) in kept:
                    new[start : start + n, i] = kept[plan, i]
            start += n
        self.edge = np.concatenate([self.edge[rest], new])

    def write(self) -> list:
        """Give the meshes their new triangles. Returns the indices of those changed."""
        changed = []
        for i, (me, first, count) in enumerate(self.meshes):
            mine = self.obj == i
            broken = np.zeros(len(me.polygons), bool)
            broken[self.face[mine & ~self.old]] = True
            if not broken.any():
                continue
            changed.append(i)
            # vertices of this mesh, numbered again
            number = np.full(self.vertices, -1, np.int64)
            number[first : first + count] = np.arange(count)
            total, start, pairs = count, sum(n for _, _, n in self.meshes), []
            for a, b in self.pairs:
                use = np.nonzero(number[a] >= 0)[0]
                pairs.append((number[a[use]], number[b[use]]))
                number[start + use] = total + np.arange(len(use))
                total, start = total + len(use), start + len(a)

            tris = np.nonzero(mine)[0]
            tris = tris[broken[self.face[tris]]]
            whole = np.nonzero(~broken)[0]
            begin, size = ground._get(me.polygons, "loop_start"), ground._get(me.polygons, "loop_total")
            n = size[whole]
            loops = np.repeat(begin[whole] - np.cumsum(n) + n, n) + np.arange(n.sum())
            index = np.concatenate([np.repeat(loops[:, None], 3, 1), np.repeat(self.loop[tris], 3, 0)])
            weight = np.concatenate([np.tile([1.0, 0, 0], (len(loops), 1)), self.bary[tris].reshape(-1, 3)])
            corner = ground._get(me.loops, "vertex_index")
            corners = np.concatenate([corner[loops], number[self.vert[tris]].reshape(-1)])
            # the pieces take the place of their face
            faces = np.concatenate([whole, self.face[tris]])
            sizes = np.concatenate([n, np.full(len(tris), 3)])
            order = np.argsort(faces, kind="stable")
            begin = (np.cumsum(sizes) - sizes)[order]
            sizes = sizes[order]
            at = np.repeat(begin - np.cumsum(sizes) + sizes, sizes) + np.arange(sizes.sum())
            ground._rebuild(
                me, pairs, corners[at], (index[at], weight[at]), faces[order], size=sizes
            )
        return changed


def refine(objects, stroke) -> list:
    """Split the triangles of these objects (see ``_Soup``) for a stroke. ``stroke``: like
    ``Painter.stroke``, with ``quality``. Returns the indices of the objects changed."""
    soup = _Soup(objects)
    before = len(soup.vert)
    todo = np.nonzero(soup.look)[0]
    for _ in range(PASSES):
        if not len(todo) or len(soup.vert) - before > MOST:
            break
        side = soup.longest(todo)
        longest = soup.length[soup.edge[todo, side]]
        tri = soup.pos[soup.place[todo]]
        need = _needs(tri, soup.alpha[todo], soup.change[todo], stroke, longest)
        if not need.any():
            break
        soup.split(todo[need])
        todo = np.nonzero(soup.fresh & soup.look)[0]
    return soup.write()
