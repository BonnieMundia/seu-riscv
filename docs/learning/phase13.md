# Phase 13: publishing the raw data

## What was added and why
- `studies/seu/release/make_package.py` (`make data-package`) packs the four campaigns, their settings and a column guide
  into one 3.4 MB zip, then unpacks and tests it. Without it, the results exist only on one laptop.
- `verify.py` travels inside the zip. A stranger can check the data with plain Python. Without it, a
  damaged or edited file would look normal.
- `replay.py` (`make data-replay`) draws all 307,084 samples again from their seeds and repeats 400 simulations.
  It shows that the data comes from this code. Without it, you could only claim so.

**Checksum:** a short fingerprint of a file (SHA-256). Change one bit and the fingerprint changes.
It finds damage, but someone who edits the data can also make a new fingerprint. That is why `verify.py` counts the
failures again too, and why the replay exists.

## What was tested (23 December 2026)
- Four faults made on purpose were all found: one flipped bit, one changed outcome with a repaired checksum, one deleted
  row, one missing file.
- In a fresh copy of the repository, the packaged data gave the same result files and figures.
- 307,084 of 307,084 samples redrawn the same; 400 of 400 repeated simulations the same.

## Do it yourself
1. `make data-package` twice. Expected: the same sha256 both times. Why? (Fixed dates and order in the zip.)
2. Unpack the zip, change one `masked` to `sdc` in `data/e5.csv`, run `python3 verify.py`. Expected: `FAILED`.
3. Predict, then look in `data/e2.csv`: can an `h2` row with unit `regfile` have the outcome `sdc`? Expected: none.
4. Average the E1 unit rates and compare with the E5 `h0` chip rate. Why is the plain average wrong?
   (Each unit had the same number of runs, but the units have very different sizes.)

## Sources
- NIST FIPS 180-4, *Secure Hash Standard* (SHA-256).
- Python documentation: `hashlib`, `zipfile` (`ZipInfo.date_time`), `random` (`Random(seed)`).
