"""Live progress bar for a LibreLane run (read-only: it only looks at the run's step folders).

    progress.py h5 [--ref h4] [--once]

LibreLane makes one numbered folder per step. Steps differ hugely in length (routing takes
minutes, checks take milliseconds), so the bar weights each step by how long it took in a
finished reference run. It is an estimate: the percentage is of the reference's time profile.
"""
import argparse
import glob
import os
import re
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def newest_run(variant, finished):
    runs = sorted(glob.glob(os.path.join(ROOT, "build/seu/synth", variant, "runs", "RUN_*")))
    if finished:
        runs = [r for r in runs if os.path.exists(os.path.join(r, "final", "metrics.json"))]
    return runs[-1] if runs else None


def steps(run):
    """[(name without its number, start time)] in order."""
    out = []
    for d in glob.glob(os.path.join(run, "[0-9]*-*")):
        n, name = re.match(r"(\d+)-(.*)", os.path.basename(d)).groups()
        out.append((int(n), name, os.stat(d).st_birthtime))
    return [(name, t) for _, name, t in sorted(out)]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("variant")
    ap.add_argument("--ref", default="h4")
    ap.add_argument("--once", action="store_true")
    a = ap.parse_args()
    ref_run = newest_run(a.ref, True)
    if not ref_run:
        raise SystemExit(f"no finished run of {a.ref} to use as reference")
    ref = steps(ref_run)
    t0 = ref[0][1]
    total = os.path.getmtime(os.path.join(ref_run, "final", "metrics.json")) - t0
    start = {name: (t - t0) / total for name, t in ref}
    while True:
        run = newest_run(a.variant, False)
        cur = steps(run) if run else []
        if cur:
            done = os.path.exists(os.path.join(run, "final", "metrics.json"))
            name = "finished" if done else cur[-1][0]
            f = 1.0 if done else start.get(cur[-1][0], 0.0)
            mins = (time.time() - cur[0][1]) / 60
            bar = "#" * int(40 * f) + "-" * (40 - int(40 * f))
            print(f"\r\033[K{a.variant} [{bar}] {100*f:3.0f}%  step {len(cur)}/{len(ref)} "
                  f"{name}  {mins:.0f} min", end="", flush=True)
            if done:
                break
        if a.once:
            break
        time.sleep(2)
    print()


if __name__ == "__main__":
    main()
