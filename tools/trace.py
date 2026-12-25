"""trace.py WHAT: what a trace says, worked out from the trace itself. names | title"""
import re, sys
from pathlib import Path
root = Path(__file__).resolve().parents[1]
def row(text, key):
    line = next(l for l in text.splitlines() if l.startswith(key + ':'))
    return dict((a.rsplit(' ', 1)[0], int(a.rsplit(' ', 1)[1])) for a in line.split(':', 1)[1].strip().split(', '))
what = sys.argv[1]
if what == 'names':
    gl = (root / 'probe/gl.txt').read_text().split(); fw = (root / 'probe/glfw.txt').read_text().split()
    print(f'names: {len(fw)} window and {len(gl)} device')
elif what == 'layout':
    t = (root / 'trace/layout.txt').read_text()
    g = lambda k: re.search(r'^' + k + r' (\S+)', t, re.M).group(1)
    print(f"layout: {g('version')}, java {g('java')}, {g('jars')} jars, assets {g('assets')}")
elif what.startswith('point-'):
    t = (root / f'trace/{what}.txt').read_text()
    g = lambda pat: re.search(pat, t, re.M)
    frames = g('^frames ([0-9]+)').group(1); r = g('^records in ([0-9]+) handed on ([0-9]+) turned away ([0-9]+)')
    sc = g('^screen ([0-9]+) by ([0-9]+) at ([0-9]+) .set by us.'); dev = g('^device (.+)$').group(1)
    print(f'{what}: {frames} frames, {r.group(1)} records in, {r.group(2)} handed on, {r.group(3)} turned away, screen {sc.group(1)} by {sc.group(2)} at {sc.group(3)} set by softpoint, device {dev}')
elif what == 'programs':
    law = root / 'law/light.lean'
    have = len(re.findall(r'^law program_[0-9a-f]{16}\b', law.read_text(), re.M)) if law.exists() else 0
    want = int(re.search(r'programs (\d+)', (root / 'trace/title.txt').read_text()).group(1))
    print(f'programs: {have} of {want} have a law')
else:
    t = (root / f'trace/{what}.txt').read_text()
    d, w = row(t, 'device'), row(t, 'window')
    frames = int(re.search(r'^frames (\d+)', t, re.M).group(1)); programs = int(re.search(r'programs (\d+)', t).group(1))
    print(f'{what}: {frames} frames, {len(d)} device calls and {len(w)} window calls, {programs} programs')
