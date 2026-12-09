"""Stabilise the hand-held iPhone shots (vidstab, 2 passes) and cut a 16:9 band around the action.
Writes part4/assets/stab_<clip>.mp4 (1920x1080, 25 fps)."""
import os
import subprocess
import sys

RUSH = '/mnt/user-data/uploads/Josselin/videos'
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets')
# clip: (start s, duration s, band top as a fraction of the portrait height)
CLIPS = {'IMG_2673': (4.0, 20.0, 0.34), 'IMG_2677': (6.0, 11.0, 0.12), 'IMG_2678': (10.0, 10.5, 0.56)}


def run(name):
    ss, dur, top = CLIPS[name]
    src = os.path.join(RUSH, name + '.MOV')
    trf = '/tmp/stab/%s.trf' % name
    pre = 'fps=25,scale=1080:1920'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(ss), '-t', str(dur), '-i', src, '-vf',
                    pre + ',vidstabdetect=shakiness=8:accuracy=15:result=%s' % trf, '-f', 'null', '-'], check=True)
    y = int(1920 * top)
    vf = (pre + ',vidstabtransform=input=%s:smoothing=60:zoom=4:optzoom=0:interpol=bicubic,unsharp=5:5:0.6,'
          'crop=1080:608:0:%d,scale=1920:1080:flags=lanczos' % (trf, y))
    out = os.path.join(OUT, 'stab_%s.mp4' % name)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(ss), '-t', str(dur), '-i', src, '-vf', vf, '-an',
                    '-c:v', 'libx264', '-crf', '16', '-preset', 'fast', '-pix_fmt', 'yuv420p', out], check=True)
    print(out)


if __name__ == '__main__':
    for n in (sys.argv[1:] or CLIPS):
        run(n)
