# Which licence covers what

| Part | Licence |
|---|---|
| Code, and everything not listed below | MIT, see `LICENSE` |
| Paper, tables and figures: `studies/seu/paper/` | [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/) (CC BY 4.0), © 2026 Boniface Mundia |
| Raw campaign data (`make data-package`) | CC BY 4.0, © 2026 Boniface Mundia |
| `platform/rtl/picorv32/` | ISC, © Claire Xenia Wolf, see `platform/rtl/picorv32/COPYING` |
| `studies/seu/board/lib/seu.pretty/` | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/): edited copies of KiCad library footprints |

To credit the paper or a figure: name the author and the title, link to this repository and to the
licence, and say if you changed anything.

## Files that contain other people's work
- **PicoRV32 (ISC).** The hardened cores that `make_core.py` generates and the gate-level chips in
  `studies/seu/explorer/` (`data/h*.json.gz`, `explorer.html`) are made from PicoRV32. Keep its
  copyright notice with any copy of them.
- **SkyWater SKY130 open PDK (Apache License 2.0).** The explorer data, the film and the layout results
  use its standard cells: <https://github.com/google/skywater-pdk>. The PDK itself is not in this repository.
- **KiCad libraries (CC BY-SA 4.0 with an exception for designs).** The schematic and the PCB contain library
  symbols and footprints, which the exception allows without share-alike. It does not cover passing on
  library parts as a library, so `seu.pretty` keeps KiCad's licence: <https://www.kicad.org/libraries/license/>.
