# Catalogue `CTLG_261214`: new geometries with Mikrostegs and lead-ins

*Written by `cutting-sheets/scripts/make_mikrosteg_catalogue.py` from the new geometries of the key (14/12/2026):
`barcoded_specimens/` and `Fir_Tree_Specimens/`, and the workshop sample `Muster_Anschnitt.dxf`.*

**Not used yet by `make_plan.py`** (user, 14/12/2026: no new cutting plans for now). The orders still use
`CTLG_261102`.

| File | Content |
|---|---|
| `geometries.dxf` | 470 blocks: every block of the barcoded files (`X_<type>_NN`, `N_MINA_NN`, `N_MIPU_NN`, `W_FULL`) and the fir-tree outlines without code (`FT_<type>`), each with its 2 Mikrostegs and lead-ins; the blocks are inserted in the model space, one row per file |
| `geometries_safety_zones.pdf` | detail of a Mikrostegs with dimensions, one page per type (block `_00`) with the 5 mm safety zone, mark of the test samples (test 10 = two squares) |
| `source/Muster_Anschnitt.dxf` | the workshop sample (NT20 with its two Mikrostegs and lead-ins) |
| `validation.csv` | per block: outline size, number of Mikrostegs, size with the safety zone; check against the workshop sample |

## Mikrostegs

The new geometries have 2 half-circle recesses R 1.5 mm in their outline. As on the workshop sample (an X_NT20_65):

- the recess is open over **1.2 mm** at its deepest point: the specimen stays held by this bridge (Mikrosteg);
- a straight **lead-in of 3.5 mm** starts at one end of the opening, parallel to the axis of the recess, and ends
  2.1 mm out of the specimen: the waterjet starts there. Same layer and colour as the recess.

Side of the lead-in, as on the sample: on the recess of the end without code, x = +0.6 mm in the frame of the recess
(centre at the origin, +y into the specimen); on the recess of the side of the coded head, x = −0.6 mm; mirrored for a
mirrored specimen. N_MINA, N_MIPU and W_FULL (no side recess): x = +0.6 mm on both.

**Check**: the rebuilt X_NT20_65 against the sample, recess by recess in the frame of the recess: opening and lead-in
identical (largest deviation 0.0003 mm). The sample was drawn on the outline of before 14/12 (105.89 mm instead of
105.69 mm), so the distance between its two recesses is 103.03 mm instead of 102.87 mm; only the Mikrostegs are
compared.

## Other changes

- **W_FULL** (laser engraving strip): top-left corner chamfer **8 mm** (the other three stay 5 mm), rolling direction
  up: gives the position and the side of the strip after the cut.
- **Safety zone**: 5 mm around the outline of the specimen and around the lead-ins, so 7.1 mm in front of each lead-in.
  Sizes with the zone: 40.0 × 117.8 mm (105.69 mm types), 40.0 × 92.8 mm (80.69 mm types), 40.0 × 178.2 mm (UT100),
  64.0 × 94.3 mm (N_MINA, N_MIPU), 40.0 × 154.3 mm (W_FULL).

## Run

```bash
py cutting-sheets/scripts/make_mikrosteg_catalogue.py --key D:/Josselin --sample <path>/Muster_Anschnitt.dxf
```
