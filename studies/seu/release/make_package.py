#!/usr/bin/env python3
"""Pack the raw campaign data for publication (make data-package), then unpack and test it.

Output: build/seu/release/seu-riscv-data-v<N>.zip and its .sha256. The same inputs always give the same
zip (fixed file dates and order), so the checksum identifies the content. Nothing is uploaded.
"""
import hashlib
import os
import subprocess
import sys
import tempfile
import zipfile

VERSION = 1
HERE = os.path.dirname(os.path.abspath(__file__))
SEU = os.path.dirname(HERE)
OUT = os.path.join(SEU, "..", "..", "build", "seu", "release")
NAME = f"seu-riscv-data-v{VERSION}"
EXPS = ("e1", "e2", "e3", "e5")
VARIANTS = ("h0", "h1", "h2", "h3", "h4", "h5")

FILES = {"README.md": "release/DATA_README.md", "verify.py": "release/verify.py",
         "hypotheses.md": "docs/hypotheses.md", "golden_runs.json": "results/golden_runs.json"}
for e in EXPS:
    FILES[f"data/{e}.csv"] = f"results/raw/{e}.csv"
    FILES[f"data/{e}.meta.json"] = f"results/raw/{e}.meta.json"
    FILES[f"experiments/{e}.yaml"] = f"experiments/{e}.yaml"
    FILES[f"summary/{e}_hypotheses.json"] = f"results/{e}_hypotheses.json"
for e in ("e1", "e3"):
    FILES[f"summary/{e}_rates.json"] = f"results/{e}_rates.json"
for v in VARIANTS:
    FILES[f"targets/soc_{v}.yaml"] = f"targets/soc_{v}.yaml"
    FILES[f"targets/ff_list_{v}.json"] = f"targets/ff_list_{v}.json"


def main():
    os.makedirs(OUT, exist_ok=True)
    content = {}
    for name, source in FILES.items():
        with open(os.path.join(SEU, source), "rb") as f:
            content[name] = f.read()
        if b"/Users/" in content[name] or b"/home/" in content[name]:
            sys.exit(f"{source} contains a personal folder path: not packed")
    content["SHA256SUMS"] = "".join(f"{hashlib.sha256(content[n]).hexdigest()}  {n}\n" for n in sorted(content)).encode()
    path = os.path.join(OUT, NAME + ".zip")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for n in sorted(content):
            info = zipfile.ZipInfo(f"{NAME}/{n}", (2026, 12, 23, 0, 0, 0))
            info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            z.writestr(info, content[n])
    with open(path, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    with open(path + ".sha256", "w") as f:
        f.write(f"{digest}  {NAME}.zip\n")
    with tempfile.TemporaryDirectory() as tmp:                 # test what a reader will get
        with zipfile.ZipFile(path) as z:
            z.extractall(tmp)
        r = subprocess.run([sys.executable, "-I", os.path.join(tmp, NAME, "verify.py")])
    if r.returncode:
        sys.exit("the package failed its own check")
    print(f"\n{os.path.relpath(path)}: {len(content)} files, {os.path.getsize(path)/1e6:.1f} MB\nsha256 {digest}")


if __name__ == "__main__":
    main()
