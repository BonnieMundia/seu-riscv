# Environment

Recorded 2026-10-08.

```
Verilator 5.052 2026-09-05 rev vUNKNOWN-built20260905
Icarus Verilog version 13.0 (stable) (v13_0)
Yosys 0.69+post (git sha1 143eb14f9cc55d6f8927e68523b0c9d2166ed02c, Release, AppleClang clang++ 21.0.0.21000334)
riscv64-unknown-elf-gcc (g6afcc4f6d) 16.1.0
GNU objcopy (GNU Binutils) 2.46
cocotb 2.1.0
Python 3.9.6 (venv at ~/.venv)
macOS 27.0.1 (26A434)
Chip: Apple M5, 10 cores
PicoRV32 upstream commit: ef203c2b0a3fb793280f5114941416c425c5b461
```

## LibreLane (installed 2026-12-12, approved by Boniface the same day)
- LibreLane **3.0.17**, from nixpkgs (prebuilt binaries from cache.nixos.org, nothing compiled),
  pinned to the snapshot `nixpkgs-27.05pre1139721.aa994752b268`:
  `nix --extra-experimental-features 'nix-command flakes' build 'https://releases.nixos.org/nixpkgs/nixpkgs-27.05pre1139721.aa994752b268/nixexprs.tar.zst#librelane' -o ~/eda/librelane-3.0.17`
  Binary: `~/eda/librelane-3.0.17/bin/librelane`. Bundles OpenROAD 26Q3 and the rest of the flow.
- Why not LibreLane's own flake: its build from source failed on 12 Dec (hash mismatch of the
  yosys-slang source snapshot, an upstream reproducibility problem), and its FOSSi binary cache is
  ignored here because this user is not a trusted Nix user (enabling it needs sudo).
- SKY130 PDK: downloaded by LibreLane (ciel) into `~/.ciel`, open_pdks commit
  8afc8346a57fe1ab7934ba5a6056ea8b43078e71 (librelane/pdk_hashes.yaml at 3.0.17).

## Not found on 2026-10-08 (to fix)
- LibreLane: NOT installed (re-checked 2026-10-08; installed 2026-12-12, see above). Shell history shows
  `python3 -m pip install --upgrade librelane`, but no Python has the package: Homebrew
  Python 3.14 is EXTERNALLY-MANAGED (PEP 668), so a global pip install is refused. The Nix
  store (71 entries) has no LibreLane, OpenROAD, Magic or KLayout; only the nixpkgs recipe
  (pkgs/by-name/li/librelane). Nix is at /nix/var/nix/profiles/default/bin (not on PATH).
  Needed by Gate 3 (18 Dec). Version: TBD.
- Waveform viewer (GTKWave / Surfer): not found. Needed only for debugging.
- Python venv uses Python 3.9.6 (macOS system Python). Works today; consider 3.11+ later.

## Python packages
Pinned in `platform/requirements.lock` (`~/.venv/bin/python -m pip freeze`, 2026-11-02).
Quirk: `~/.venv/bin/pip` (and `pip3.14`, dated 8 Oct) point at a different Python and see
no packages; always use `~/.venv/bin/python -m pip`. Neither
session upgrades packages; changes go through a platform request.
PicoRV32 upstream commit: `platform/rtl/picorv32/UPSTREAM_COMMIT`.
