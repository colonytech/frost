#!/usr/bin/env python3
"""pace.py FOLDER: how long one run of each braid takes on this machine, on one lane: the law is handed the first set of
numbers kept beside it, run a few hundred thousand times with one number moving, and the clock is read. measured, never guessed."""
import json, os, re, subprocess as sp, sys
from pathlib import Path
folder = Path(sys.argv[1]); cc = os.environ.get('CC', 'cc'); rows = []
for law in sorted(folder.glob('*.lean')):
    name = law.stem; face = json.loads((folder / f'{name}.json').read_text()); src = (folder / f'{name}.c').read_text()
    if not (folder / f'{name}.inc').exists(): continue
    body = src.replace('        runs(&W);', '''        { struct timespec t0, t1; long long sum = 0; clock_gettime(CLOCK_MONOTONIC, &t0);
          for (int n = 0; n < 200000; n++) { W.a[0] += 7; runs(&W); sum += W.out[0]; runs(&W); }
          clock_gettime(CLOCK_MONOTONIC, &t1); fprintf(stderr, "%.1f %lld\\n", ((t1.tv_sec - t0.tv_sec) * 1e9 + (t1.tv_nsec - t0.tv_nsec)) / 400000.0, sum); return 0; }
        runs(&W);''').replace('#include <stdio.h>', '#include <stdio.h>\n#include <time.h>')
    (folder / f'{name}.pace.c').write_text(body)
    if sp.run([cc, '-O2', '-w', '-I', folder, folder / f'{name}.pace.c', '-o', folder / f'{name}.pace', '-lm'], capture_output=True).returncode: continue
    r = sp.run([folder / f'{name}.pace'], input=(folder / f'{name}.vec').read_text(), capture_output=True, text=True)
    try: ns = float(r.stderr.split()[0])
    except Exception: continue
    rows.append((face['stage'], face['instructions'], ns, name, bool(face['samplers'])))
for stage in ('vertex', 'fragment'):
    v = sorted(x[2] for x in rows if x[0] == stage)
    if v: print(f"{stage}: {len(v)} programs, one run takes {v[0]:.0f} ns at least, {v[len(v) // 2]:.0f} in the middle, {v[-1]:.0f} at most")
big = max(rows, key=lambda x: x[1]); print(f'the longest braid, {big[1]} instructions: {big[2]:.0f} ns a run')
json.dump(rows, open(folder / 'pace.json', 'w'))
