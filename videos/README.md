# Lab videos (4 parts, no sound, ETH corporate design)

| Folder | Content |
|---|---|
| `lib/` | `eth_style.py` (ETH colours, Arial/Liberation Sans, 1920x1080 at 25 fps, specimen outlines), `extract_sheet.py` (real outlines from the SLOWINTFAST_210 DXF) |
| `style/` | style frames (reference look): title card, geometry card, photo with callouts |
| `checklist/` | `shot_list.pdf`: photos and videos still to take |
| `part1/nesting/` | nesting animation: `render_nesting.py plain|obstacles` → `part1/out/nesting_*.mp4` |

Rendered videos (`*.mp4`) are not in git. Rushes: USB key `D:\Josselin` (photos, `videos/`).
Rebuild: `python3 videos/lib/extract_sheet.py`, then the scripts above (needs pycairo, shapely, scipy, ffmpeg).
