"""Render Part 4 (50 kN quasi-static test): every scene to part4/out/scenes/<n>.mp4, then one film with hard cuts:
part4/out/part4_50kN_test.mp4 (1920x1080, 25 fps, no sound).

Run: python3 render_part2.py [scene names to re-render | all]   (no argument: render the missing scenes only)
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scenes_p4 as P  # noqa: E402
from engine import Writer  # noqa: E402

OUT = os.path.join(HERE, '..', 'out')
SC = os.path.join(OUT, 'scenes')
SCENES = [
    ('01_title', P.title), ('02_pick', P.pick), ('03_to_cameras', P.to_cameras), ('04_qr_software', P.qr_software),
    ('05_to_grips', P.to_grips), ('06_test', P.test_run), ('07_unload', P.unload), ('08_dic', P.dic),
    ('09_end', P.end_card),
]


def main(force):
    os.makedirs(SC, exist_ok=True)
    files = []
    for name, gen in SCENES:
        p = os.path.join(SC, name + '.mp4')
        files.append(p)
        if os.path.exists(p) and name not in force and 'all' not in force:
            continue
        w = Writer(p)
        n = 0
        for f in gen():
            w.write(f)
            n += 1
        w.close()
        print(name, n, 'frames', flush=True)
    final = os.path.join(OUT, 'part4_50kN_test.mp4')
    inputs = sum([['-i', f] for f in files], [])
    fc = ''.join('[%d:v]' % k for k in range(len(files))) + 'concat=n=%d:v=1:a=0[out]' % len(files)
    subprocess.run(['ffmpeg', '-v', 'error', '-y'] + inputs + ['-filter_complex', fc, '-map', '[out]', '-c:v',
                    'libx264', '-crf', '16', '-preset', 'medium', '-pix_fmt', 'yuv420p', final], check=True)
    d = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of',
                                       'csv=p=0', final]))
    print(final, '%.1f s' % d)


if __name__ == '__main__':
    main(sys.argv[1:])
