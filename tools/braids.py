#!/usr/bin/env python3
"""braids.py make | read | closed | hold | back | pace: the game's own programs as braids, and what is known of them.

make reads every program the probe kept, writes it as a braid, has glean read it, holds it against a float machine and times it,
and keeps what was found in trace/braids.json: names, counts and numbers, and no line of any program. the other words say one
thing each from that file, for the graph to hear."""
import json, os, platform, re, subprocess as sp, sys
from pathlib import Path
root = Path(__file__).resolve().parents[1]; kept = root / 'trace/braids.json'; what = sys.argv[1] if len(sys.argv) > 1 else 'read'
if what == 'make':
    src = root / '.build/programs/src'; out = root / '.build/programs/out'
    files = sorted(src.glob('*'))
    if not files: sys.exit('the programs the probe kept are not here: .build/programs/src')
    glean = os.environ.get('GLEAN', 'glean')
    sp.run(['rm', '-rf', out]); r = sp.run([sys.executable, root / 'tools/braid.py', *files, '--out', out, '--vectors', '48'], capture_output=True, text=True)
    written = len(list(out.glob('*.lean')))
    sp.run([sys.executable, root / 'tools/hold.py', out], env={**os.environ, 'GLEAN': glean})
    p = sp.run([sys.executable, root / 'tools/pace.py', out], capture_output=True, text=True); print(p.stdout.strip())
    rows = json.loads((out / 'held.json').read_text()); pace = {r[3]: r[2] for r in json.loads((out / 'pace.json').read_text())}
    for r in rows: r['ns'] = pace.get(r['name']); r.pop('ns a run', None)
    version = sp.run([glean, '--glean-version'], capture_output=True, text=True).stdout.split('/')[0].strip()
    chip = sp.run(['sysctl', '-n', 'machdep.cpu.brand_string'], capture_output=True, text=True).stdout.strip() or platform.processor() or platform.machine()
    kept.write_text(json.dumps({'sources': len(files), 'written': written, 'glean': version, 'machine': chip, 'programs': rows}, indent=1) + '\n')
    what = 'read'
if not kept.exists(): sys.exit('trace/braids.json is not there: make it')
k = json.loads(kept.read_text()); P = k['programs']; n = k['sources']
mid = lambda stage: sorted(p['ns'] for p in P if p['stage'] == stage and p.get('ns') is not None)
if what == 'read': print(f"read: {k['written']} of {n} programs of the game are written as braids, {sum(p['instructions'] for p in P)} instructions on {sum(p['wires'] for p in P)} wires")
elif what == 'closed': print(f"closed: {sum(bool(p.get('closed')) for p in P)} of {n} are laws of a closed world, read by {k['glean']}")
elif what == 'hold':
    good = [p for p in P if p.get('numbers') and p['agree'] >= p['numbers'] * 0.98]
    print(f"hold: {len(good)} of {n} hold, {sum(p.get('agree', 0) for p in P)} of {sum(p.get('numbers', 0) for p in P)} numbers agree, the worst within {max(p.get('worst', 1) for p in P):.1e}")
elif what == 'back': print(f"back: {sum(bool(p.get('back')) and p.get('wrong') == 0 for p in P)} of {n} come back to nothing, {sum(p.get('asked', 0) for p in P)} wires looked at and {sum(max(0, p.get('wrong', 0)) for p in P)} wrong")
elif what == 'pace':
    v, f = mid('vertex'), mid('fragment')
    print(f"pace: a vertex in {v[len(v) // 2]:.0f} ns and a pixel in {f[len(f) // 2]:.0f} ns in the middle, {f[-1]:.0f} ns at most, on one lane of {k['machine']}")
