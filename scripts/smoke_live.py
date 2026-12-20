"""Real calls to the four platforms (spec 7.4 step 5).

    RUN_LIVE_TESTS=1 python scripts/smoke_live.py [seed] [--related]

Prints per-platform keyword counts, warnings and the wall time of one seed x standard x 4 platforms.
"""
import asyncio
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

from ac_core import Pipeline, Settings, build_options  # noqa: E402


async def main() -> int:
    if os.environ.get("RUN_LIVE_TESTS") != "1":
        print("set RUN_LIVE_TESTS=1 to make real network calls")
        return 2
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    seed = args[0] if args else "ceramic mug"
    opts = build_options({"seeds": [seed], "include_related_searches": "--related" in sys.argv})
    t0 = time.perf_counter()
    res = await Pipeline(Settings()).run(opts)
    dt = time.perf_counter() - t0
    c = res.summary["counts"]
    print(json.dumps({"seed": seed, "seconds": round(dt, 2), "rows": len(res.rows), "by_platform": c["by_platform"],
                      "queries_planned": c["queries_planned"], "queries_with_results": c["queries_with_results"],
                      "queries_failed": c["queries_failed"], "warnings": res.summary["warnings"],
                      "top_keywords": res.summary["top_keywords"][:5], "top_questions": res.summary["top_questions"][:5]},
                     ensure_ascii=False, indent=2))
    ok = all(c["by_platform"].get(p, 0) > 0 for p in opts.platforms)
    print("ALL PLATFORMS RETURNED KEYWORDS" if ok else "SOME PLATFORMS RETURNED NOTHING", f"in {dt:.2f}s")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
