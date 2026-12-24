"""Measure how the shipped BSP sector trees were built.

Used to pick the default world-builder parameters per variant
(madformats.worldbuild.BuildParams). Run: uv run python scripts/bsp_sector_stats.py
"""

import collections
import statistics
import sys
from pathlib import Path

from madformats.bsp import load_bsp
from madformats.sections import RW_AtomicSector, RW_PlaneSector


def variant_of(path: Path) -> str:
    return path.stem.rsplit("_", 1)[-1]


def main(levels: Path) -> None:
    per = collections.defaultdict(lambda: collections.defaultdict(list))
    for path in sorted(levels.glob("*/*.bsp")):
        world = load_bsp(path)
        s = per[variant_of(path)]
        wmin = world.struct.boxMin
        wmax = world.struct.boxMax
        s["world_extent"].append(max(wmax.x - wmin.x, wmax.y - wmin.y, wmax.z - wmin.z))

        def visit(node, depth, box_inf, box_sup, s=s):
            if isinstance(node, RW_AtomicSector):
                st = node.struct
                s["depth"].append(depth)
                if st.triangles:
                    s["tris"].append(len(st.triangles))
                    s["verts"].append(len(st.vertices))
                    s["sector_extent"].append(max(b - a for a, b in zip(box_inf, box_sup)))
                    s["window_span"].append(
                        max(t.materialIndex for t in st.triangles)
                    )
                else:
                    s["empty"].append(1)
                    s["empty_base"].append(st.matListWindowBase)
                return
            assert isinstance(node, RW_PlaneSector)
            ps = node.struct
            axis = {0: 0, 4: 1, 8: 2}[ps.type.value]
            size = box_sup[axis] - box_inf[axis]
            s["split_frac"].append((ps.value - box_inf[axis]) / size if size else 0.5)
            s["overlap_frac"].append(
                (ps.left_value - ps.right_value) / size if size else 0.0
            )
            s["left_le_value"].append(ps.right_value <= ps.value <= ps.left_value)
            s["axis"].append(axis)
            l_sup = list(box_sup)
            l_sup[axis] = ps.left_value
            r_inf = list(box_inf)
            r_inf[axis] = ps.right_value
            visit(node.left_child, depth + 1, box_inf, l_sup)
            visit(node.right_child, depth + 1, r_inf, box_sup)

        visit(
            world.root_sector,
            0,
            [wmin.x, wmin.y, wmin.z],
            [wmax.x, wmax.y, wmax.z],
        )

    for variant, s in sorted(per.items()):
        print(f"== {variant}")
        for key in (
            "tris",
            "verts",
            "sector_extent",
            "world_extent",
            "depth",
            "split_frac",
            "overlap_frac",
            "window_span",
        ):
            v = s[key]
            if not v:
                continue
            q = statistics.quantiles(v, n=20) if len(v) > 1 else [v[0]] * 19
            print(
                f"  {key:14} n={len(v):5} min={min(v):10.3f} p5={q[0]:10.3f} "
                f"med={statistics.median(v):10.3f} p95={q[-1]:10.3f} max={max(v):10.3f}"
            )
        print(f"  empty leaves   {len(s['empty'])}, base values {collections.Counter(s['empty_base'])}")
        print(f"  right<=value<=left {collections.Counter(s['left_le_value'])}")
        print(f"  axis           {collections.Counter(s['axis'])}")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "Levels"))
