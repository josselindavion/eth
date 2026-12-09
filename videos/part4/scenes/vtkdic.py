"""Minimal reader for the legacy binary VTK meshes written by the DIC software."""
import re, numpy as np

def read_mesh(path):
    b = open(path, 'rb').read()
    def find(tok, start=0):
        return b.index(tok, start)
    i = find(b'POINTS ')
    line_end = b.index(b'\n', i)
    n = int(b[i:line_end].split()[1])
    pts = np.frombuffer(b, '>f8', n * 3, line_end + 1).reshape(n, 3)
    j = find(b'POLYGONS ', line_end)
    le = b.index(b'\n', j)
    hdr = b[j:le].split()
    # VTK 5.1: OFFSETS vtktypeint64 then CONNECTIVITY vtktypeint64
    k = find(b'OFFSETS', le); ke = b.index(b'\n', k)
    no = int(hdr[1])
    off = np.frombuffer(b, '>i8', no, ke + 1)
    c = find(b'CONNECTIVITY', ke + 1 + 8 * no); ce = b.index(b'\n', c)
    nc = int(hdr[2])
    conn = np.frombuffer(b, '>i8', nc, ce + 1)
    tris = conn.reshape(-1, 3) if np.all(np.diff(off) == 3) else None
    fields = {}
    p = find(b'POINT_DATA', ce)
    for m in re.finditer(rb'\n([A-Za-z_0-9]+) 1 (\d+) double\n', b[p:]):
        name = m.group(1).decode(); cnt = int(m.group(2))
        fields[name] = np.frombuffer(b, '>f8', cnt, p + m.end())
    s = re.search(rb'SCALARS x double[^\n]*\nLOOKUP_TABLE [^\n]*\n', b[p:])
    if s:
        fields['x'] = np.frombuffer(b, '>f8', n, p + s.end())
    return pts, tris, fields
