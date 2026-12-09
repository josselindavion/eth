"""Render Part 4 (high strain rate testing): every scene to part4/out/scenes/<n>.mp4, then one film with hard
cuts between scenes: part4/out/part4_testing.mp4 (1920x1080, 25 fps, no sound).

Run: python3 render_part4.py [scene names to re-render]   (no argument: render the missing scenes only)
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scenes_p4 as P   # noqa: E402
from engine import Writer  # noqa: E402

OUT = os.path.join(HERE, '..', 'out')
SC = os.path.join(OUT, 'scenes')
SCENES = [
    ('01_title', P.title), ('02_rack', P.rack), ('03_qr', P.qr), ('04_clamp', P.clamp), ('05_check', P.check),
    ('06_real_speed', P.real_speed), ('07_slowmo', P.slowmo), ('08_fracture', P.fracture),
    ('09_removal', P.removal), ('10_end', P.end_card),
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
    # hard cuts between scenes (the title and end card fade by themselves)
    inputs = sum([['-i', f] for f in files], [])
    fc = ''.join('[%d:v]' % k for k in range(len(files))) + 'concat=n=%d:v=1:a=0[out]' % len(files)
    fc, last = [fc], '[out]'
    final = os.path.join(OUT, 'part4_testing.mp4')
    subprocess.run(['ffmpeg', '-v', 'error', '-y'] + inputs + ['-filter_complex', ';'.join(fc), '-map', last,
                    '-c:v', 'libx264', '-preset', 'slow', '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags',
                    '+faststart', final], check=True)
    print(final, round(duration(final), 1), 's')


if __name__ == '__main__':
    main(sys.argv[1:])
