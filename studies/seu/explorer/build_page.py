#!/usr/bin/env python3
"""Pack page.html, the scripts and data/ into one file, explorer.html, that opens offline."""
import base64
import glob
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.join(HERE, "..", "results")


def read(name, mode="r"):
    with open(os.path.join(HERE, name), mode) as f:
        return f.read()


def published():
    """The study's own whole-chip failure rates: {variant: {program: {rate, ci, runs}}}."""
    out = {}
    e2 = json.load(open(os.path.join(RESULTS, "e2_hypotheses.json")))["chip"]
    for key, c in e2.items():
        v, w = key.split("/")
        out.setdefault(v, {})[w] = {"rate": c["rate"], "ci": c["ci95"], "runs": c["runs"]}
    for v, c in json.load(open(os.path.join(RESULTS, "e5_hypotheses.json")))["cells"].items():
        out[v]["w2_qsort"] = {"rate": c["failure_rate"], "ci": c["ci95"], "runs": c["runs"]}
    return out


def main():
    chips = {v: base64.b64encode(read(f"data/{v}.json.gz", "rb")).decode() for v in ("h0", "h1", "h2", "h3", "h4", "h5")}
    check = json.loads(read("data/fault_check.json"))
    faults = (f"Of {check['runs']:,} runs taken from the study and replayed on these chips, "
              f"{check['same']:,} ({100 * check['same'] / check['runs']:.1f}%) ended the same way.")
    data = ("const DATA=" + json.dumps({"chips": chips, "published": published()}, separators=(",", ":"))
            + ";DATA.programs=" + read("data/programs.json") + ";")
    runs = 0                                               # every run in the study's raw results
    for name in glob.glob(os.path.join(RESULTS, "raw", "e*.csv")):
        with open(name) as f:
            runs += sum(1 for _ in f) - 1
    app = read("app.js").replace("__RUNS__", f"{runs:,}")
    page = read("page.html").replace("__FAULTS__", faults)
    for tag, text in (("DATA", data), ("ENGINE", read("engine.js")), ("SCENE", read("scene.js")), ("APP", app)):
        assert page.count(f"/*{tag}*/") == 1 and "</script" not in text
        page = page.replace(f"/*{tag}*/", text)
    with open(os.path.join(HERE, "explorer.html"), "w") as f:
        f.write(page)
    print(f"explorer.html: {len(page) / 1e6:.1f} MB, study total {runs:,} runs")


if __name__ == "__main__":
    main()
