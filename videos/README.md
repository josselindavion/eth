# Lab videos (4 parts, no sound, ETH corporate design)

| Folder | Content |
|---|---|
| `lib/` | `eth_style.py` (ETH colours, Arial/Liberation Sans, 1920x1080 at 25 fps, specimen outlines), `extract_sheet.py` (real outlines from the SLOWINTFAST_210 DXF) |
| `style/` | style frames (reference look): title card, geometry card, photo with callouts |
| `checklist/` | `shot_list.pdf`: photos and videos still to take |
| `part1/nesting/` | v1 nesting animation (own placer, with counters): `render_nesting.py plain|obstacles` |
| `part1/sparrow/` | **v2 Sparrow animation from a real Sparrow run**: `eth_sheet.json` (39 specimens, strip 318 mm), `render_sparrow.py` → `part1/out/sparrow_v2.mp4` |

Sparrow for v2: `git clone https://github.com/JeroenGar/sparrow`, in `src/util/svg_exporter.rs` remove
`&& report_type != ReportType::ExplImproving` (also save the infeasible "improving" states), `cargo build --release`,
then in `part1/sparrow/`: `python3 make_instance.py` (eth_sheet, eth_sheet_angles), `sparrow -i <name>.json -e 60 -c 30 -s 7` and `python3 render_sparrow.py <name>`.

Rendered videos (`*.mp4`) are not in git. Rushes: USB key `D:\Josselin` (photos, `videos/`).
Rebuild: `python3 videos/lib/extract_sheet.py`, then the scripts above (needs pycairo, shapely, scipy, ffmpeg).

## Part 1 – specimen manufacturing
`part1/scenes/`: `prep_photos.py` (photos from the USB key → `part1/assets/`), `align.py`, then `render_part1.py`
(needs `sparrow_v3.mp4` and `sparrow_angles_v1.mp4`, the reaming clip IMG_2607 and the ETH logo in `part1/assets/eth_logo.png`).

## Part 3 – engraving test

`part3/scenes/`: `scenes_p3.py`, `render_part3.py` → `part3/out/part3_engraving_test.mp4`. Needs the screen recording
`Screen Recording 2026-12-09 170009.mp4`, `white_laser_all`, `mid_/worst_*_laser_from_over`, `overall_*perc` and
`speckle_*perc` from the key; downscaled copies in `part3/assets/` (not in git: speckle_15/20/25.jpg at 4000 px,
grid_all.jpg at 7680 px wide).

## Part 4 – 50 kN quasi-static test

`part4/scenes/`: `scenes_p4.py`, `vtkdic.py` (reader for the binary VTK meshes of the DIC software),
`render_part4.py` → `part4/out/part4_50kN_test.mp4`. Needs the proxies `bien.mp4`, `bien2.mp4`, the screen recording
`Recording 2026-12-08 173103.mp4` and, from `50KNTESTS/UT40_030/2022_05_04_D_UT40_030_003`, the DIC file, the front
images 0–206 (even) and 390–407, and the meshes 2–206 (even) and 396, staged in `/mnt/user-data/uploads/Josselin`.

## Part 2 – laser engraving

`part2/scenes/`: `fit_dxf.py` (DXF outlines fitted on the laser-camera images img3–img6 → `part2/assets/dxf_fit.json`),
`scenes_p2.py`, `render_part2.py` → `part2/out/part2_laser_engraving.mp4`. Needs the key staged in
`/mnt/user-data/uploads/Josselin/videos` (DSC_0150, DSC_0162, img3–img6, the two screen recordings of 2026-12-09,
`_proxy/DSC_0149.mp4`, `_proxy/DSC_0151.mp4`).

## Footage rules

- No iPhone photos or videos (IMG_*) in the films from 2026-12-09 on. Part 1 still uses two iPhone sources, to replace: the reaming clip IMG_2607 and the cut-sheet photo IMG_2527.HEIC.
- Part 4 (50 kN machine) will be made from new footage; the drafts of 2026-12-09 were removed.

