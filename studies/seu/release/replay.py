#!/usr/bin/env python3
"""Can the raw campaign data be made again? Two checks against results/raw/*.csv (make data-replay).

1. Samples: every planned injection (which bit, which cycle) is drawn again from the seed in the
   experiment file and must equal its CSV row. No simulation; covers all rows.
2. Results: N rows per campaign, picked at random, are simulated again and must give the same row.
   This is a spot check, not a new campaign (N x 4 runs, 8 at a time).

    replay.py [N]        default 100
Needs the harnesses and programs: make fi VARIANT=h0 ... h5, make sw PROG=w1_matmul ...
"""
import csv
import json
import os
import random
import sys
from multiprocessing import Pool

import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "platform", "fi"))
import descriptor  # noqa: E402
from campaign import execute, plan, variants_of  # noqa: E402
from injector import binary_for  # noqa: E402

SEU = os.path.join(ROOT, "studies", "seu")


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    golden = json.load(open(f"{SEU}/results/golden_runs.json"))
    bad, todo = 0, []
    for e in ("e1", "e2", "e3", "e5"):
        exp = yaml.safe_load(open(f"{SEU}/experiments/{e}.yaml"))
        rows = {r["run_id"]: r for r in csv.DictReader(open(f"{SEU}/results/raw/{e}.csv"))}
        jobs = []
        for v in variants_of(exp):
            desc, ff = descriptor.load(f"{SEU}/targets/soc_{v}.yaml")
            for j in plan(exp, descriptor.sites(desc, ff), golden, v):
                w = j["workload"]
                j.update(study="seu", binary=binary_for(v), detect=desc.get("detect"), golden=golden[w],
                         hex=f"{ROOT}/build/seu/{w}.hex")
                jobs.append(j)
        wrong = 0
        for j in jobs:
            r, s = rows.get(j["run_id"]), j["site"]
            want = [s.signal, str(s.bit), " ".join(map(str, s.also)), str(j["cycle"]), str(j["seed"]), j["unit"]]
            wrong += r is None or [r[k] for k in ("signal", "bit", "also", "cycle", "seed", "unit")] != want
        wrong += len(rows) != len(jobs)
        print(f"{e}: {len(jobs):,} samples drawn again from the seed, {wrong} differ")
        bad += wrong
        todo += [(j, rows[j["run_id"]]) for j in random.Random(1).sample(jobs, n)]
    with Pool(8) as pool:
        new = pool.map(execute, [j for j, _ in todo], chunksize=4)
    diff = [(r["run_id"], r["outcome"], q["outcome"]) for q, (_, r) in zip(new, todo)
            if {k: str(v) for k, v in q.items()} != r]
    print(f"{len(todo)} runs simulated again, {len(diff)} differ", *diff[:10])
    sys.exit(bool(bad or diff))


if __name__ == "__main__":
    main()
