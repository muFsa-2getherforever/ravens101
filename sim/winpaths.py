"""How do players actually win?  python3 winpaths.py"""
import sys
from collections import defaultdict
from analyze import run
from dac import make_cfg
import experiments


def winpaths(cfg, n=3000, players=2):
    gs = run(cfg, ["Smart"] * players, n, 21, rotate=False)
    agg = defaultdict(float)
    for g in gs:
        for k, v in g["win_breakdown"].items():
            agg[k] += v
    tot = sum(v for k, v in agg.items() if not k.startswith("_"))
    print(f"  average winning score {tot / len(gs):.1f}")
    for k, v in sorted(agg.items(), key=lambda x: -x[1]):
        if k.startswith("_"):
            continue
        print(f"  {k:45s} {v / len(gs):5.1f} pts  ({100 * v / tot:4.1f}%)")
    print(f"  winners who completed an installation: {100 * agg['_installations_completed'] / len(gs):.0f}% (avg count)")
    print(f"  winners holding Two of a Kind:          {100 * agg['_two_kind'] / len(gs):.0f}%")
    print(f"  avg completed collections at win:       {agg['_sets'] / len(gs):.2f}")


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else "baseline"
    print(name)
    winpaths(make_cfg(**experiments.VARIANTS[name]))
