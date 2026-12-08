"""Style frames (reference look) for the lab videos, ETH corporate design. Output: videos/style/frame_*.png"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'lib'))
import eth_style as es  # noqa: E402

CSS = """
*{margin:0;padding:0;box-sizing:border-box}
body{width:1920px;height:1080px;font-family:%(F)s;color:#000;background:#fff;overflow:hidden;position:relative}
.logo{position:absolute;left:96px;top:72px;width:210px;height:64px;border:2px dashed #BDBDBD;color:#9E9E9E;
 font-size:16px;display:flex;align-items:center;justify-content:center}
.label{display:inline-block;background:%(B)s;color:#fff;font-weight:700;font-size:26px;padding:10px 18px;letter-spacing:.5px}
.h1{font-size:96px;font-weight:700;line-height:1.05;letter-spacing:-1px}
.sub{font-size:34px;color:%(M)s;margin-top:22px}
.rule{width:120px;height:8px;background:%(B)s;margin:44px 0 0}
.foot{position:absolute;left:96px;bottom:64px;font-size:20px;color:%(M)s}
.lt{position:absolute;left:96px;bottom:96px}
.lt .t{background:%(B)s;color:#fff;font-size:40px;font-weight:700;padding:16px 26px}
.lt .s{background:#fff;color:#000;font-size:26px;padding:12px 26px;display:inline-block}
.cap{font-size:24px;color:%(M)s;margin-top:8px;text-align:center}
.nm{font-size:30px;font-weight:700;text-align:center;margin-top:28px}
""" % dict(F=es.FONT, B=es.ETH['blue'], M=es.MUTED)


def page(body, name):
    html = os.path.join(HERE, '_%s.html' % name)
    open(html, 'w').write('<!DOCTYPE html><html><head><meta charset="utf-8"><style>%s</style></head><body>%s</body></html>'
                          % (CSS, body))
    out = os.path.join(HERE, 'frame_%s.png' % name)
    subprocess.run(['google-chrome', '--headless=new', '--no-sandbox', '--hide-scrollbars', '--disable-gpu',
                    '--window-size=1920,1080', '--screenshot=' + out, 'file://' + html],
                   check=True, capture_output=True)
    return out


def title():
    return page('''<div class="logo">ETH logo (official file)</div>
<div style="position:absolute;left:96px;top:330px">
 <div class="label">PART 1</div>
 <div class="h1" style="margin-top:34px">Specimen manufacturing</div>
 <div class="sub">From the specimen geometry to a clean cut edge</div>
 <div class="rule"></div></div>
<div class="foot">Mohr Lab · ETH Zurich · 2026</div>''', 'A_title')


def geometries():
    sh = es.load_sheet()
    types = ['UT40', 'NT20', 'NT06', 'CHD48', 'SHMD', 'MNAK_RECT_HOLE']
    cells = []
    s = 5.2                                   # px per mm
    for t in types:
        p = es.canonical([x for x in sh if x['alias'] == t][0])
        x0, y0, x1, y1 = p.bounds
        w, h = (x1 - x0) * s + 20, (y1 - y0) * s + 20
        d = es.svg_path(p, s, -s, -x0 * s + 10, y1 * s + 10)
        name, desc = es.TYPE_INFO[t]
        cells.append('''<div style="width:300px;display:flex;flex-direction:column;align-items:center;justify-content:flex-end">
<svg width="%.0f" height="%.0f"><path d="%s" fill="%s" stroke="%s" stroke-width="2.5" fill-rule="evenodd"/></svg>
<div class="nm">%s</div><div class="cap">%s</div></div>''' % (w, h, d, es.BLUE_LIGHT, es.ETH['blue'], name, desc))
    return page('''<div style="position:absolute;left:96px;top:80px"><div class="label">SPECIMEN GEOMETRIES</div>
<div style="font-size:44px;font-weight:700;margin-top:24px">One family, one head: the “Christmas tree” grip</div></div>
<div style="position:absolute;left:60px;right:60px;top:300px;bottom:110px;display:flex;justify-content:space-around;align-items:flex-end">%s</div>
''' % ''.join(cells), 'B_geometries')


def lower_third():
    return page('''<img src="_dsc0159.jpg" style="position:absolute;left:0;top:0;width:1920px;height:1080px;object-fit:cover">
<svg style="position:absolute;left:0;top:0" width="1920" height="1080">
 <circle cx="1668" cy="596" r="78" fill="none" stroke="#fff" stroke-width="5"/>
 <line x1="1668" y1="518" x2="1668" y2="300" stroke="#fff" stroke-width="4"/>
 <circle cx="425" cy="612" r="88" fill="none" stroke="#fff" stroke-width="5"/>
 <line x1="425" y1="524" x2="425" y2="360" stroke="#fff" stroke-width="4"/></svg>
<div style="position:absolute;left:1668px;top:244px;transform:translateX(-50%)" class="label">Notch code</div>
<div style="position:absolute;left:425px;top:304px;transform:translateX(-50%)" class="label">QR code</div>
<div class="lt"><div class="t">Laser-engraved NT20 specimen</div><div class="s">RA980 · 1.4 mm · speckle, QR code and ruler</div></div>
''', 'C_lower_third')


if __name__ == '__main__':
    for f in (title(), geometries(), lower_third()):
        print(f)
