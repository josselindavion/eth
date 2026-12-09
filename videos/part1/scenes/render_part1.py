"""Render Part 1 (specimen manufacturing): every scene to part1/out/scenes/<n>.mp4, then one film with 0.5 s
dissolves between scenes: part1/out/part1_specimen_manufacturing.mp4 (1920x1080, 25 fps, no sound).

Run: python3 render_part1.py [scene names to re-render]   (no argument: render the missing scenes only)
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scenes_a as A   # noqa: E402
import scenes_b as B   # noqa: E402
from engine import Writer  # noqa: E402

OUT = os.path.join(HERE, '..', 'out')
SC = os.path.join(OUT, 'scenes')
SCENES = [
    ('01_title', A.title), ('02_geometries', A.geometries), ('03_notch_code', A.notch_code),
    ('04_sparrow', lambda: B.sparrow(2.8)), ('05_template_sheet', B.template_to_sheet),
    ('06_cut_specimens', B.cut_specimens), ('07_ch_chain', B.ch_chain), ('08_reaming', B.reaming),
    ('09_hole_compare', B.hole_compare), ('10_sh_chain', B.sh_chain), ('11_shear_compare', B.shear_compare),
    ('12_end', A.end_card),
]
XF = 0.5


def duration(p):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of',
                                          'csv=p=0', p]))


def main(force):
    os.makedirs(SC, exist_ok=True)
    for name, gen in SCENES:
        p = os.path.join(SC, name + '.mp4')
        if os.path.exists(p) and name not in force and 'all' not in force:
            continue
        w = Writer(p)
        for f in gen():
            w.write(f)
        print(name, w.close(), 'frames', flush=True)
    files = [os.path.join(SC, n + '.mp4') for n, _ in SCENES]
    durs = [duration(f) for f in files]
    # dissolve chain
    inputs = sum([['-i', f] for f in files], [])
    fc, last, off = [], '[0:v]', 0.0
    for k in range(1, len(files)):
        off += durs[k - 1] - XF
        out = '[v%d]' % k
        fc.append('%s[%d:v]xfade=transition=fade:duration=%g:offset=%.3f%s' % (last, k, XF, off, out))
        last = out
    final = os.path.join(OUT, 'part1_specimen_manufacturing.mp4')
    subprocess.run(['ffmpeg', '-v', 'error', '-y'] + inputs + ['-filter_complex', ';'.join(fc), '-map', last,
                    '-c:v', 'libx264', '-preset', 'slow', '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags',
                    '+faststart', final], check=True)
    print(final, round(duration(final), 1), 's')


if __name__ == '__main__':
    main(sys.argv[1:])
