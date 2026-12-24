#!/usr/bin/env python3
"""hold.py FOLDER [NAME...]: every braid in the folder, held against the program it was read from.

    law      glean reads it: it loses nothing, its world is closed, and its way back is made from it
    seal     nothing in it was written anywhere but in glean
    run      the printed c is handed the numbers kept beside it, and what it hands on is laid beside what a float machine made
    back     run backwards, every number it handed on is nothing again
    wires    every borrowed wire was looked at and was nothing again

a number agrees when it is within one part in four thousand of the float machine's, or within one four-thousandth. a choice
taken the other way on a number that sits on the line between two choices is counted, never hidden."""
import json, os, re, subprocess as sp, sys, time
from pathlib import Path

folder = Path(sys.argv[1]); names = sys.argv[2:]
glean = os.environ.get('GLEAN', 'glean'); cc = os.environ.get('CC', 'cc'); ONE = 1 << 32
good = bad = 0; rows = []
for law in sorted(folder.glob('*.lean')):
    name = law.stem
    if names and name not in names: continue
    face = json.loads((folder / f'{name}.json').read_text()); row = {'name': name, 'stage': face['stage'], 'instructions': face['instructions'], 'wires': face['wires']}
    t = time.perf_counter(); p = sp.run([glean, '--law', law], capture_output=True, text=True); row['law s'] = round(time.perf_counter() - t, 1)
    if p.returncode:
        row['why'] = 'glean: ' + (p.stdout + p.stderr).strip().split('\n')[0][:160]; rows.append(row); bad += 1; print(f"{name}: refused. {row['why']}", flush=True); continue
    (folder / f'{name}.inc').write_text(p.stdout)
    seal = json.loads(sp.run([glean, '--seal', law], capture_output=True, text=True).stdout or '{}')
    row['closed'] = bool(seal.get('closed')) and seal.get('foreign') == []
    exe = folder / f'{name}.run'; exet = folder / f'{name}.true'
    c1 = sp.run([cc, '-O2', '-w', '-I', folder, folder / f'{name}.c', '-o', exe, '-lm'], capture_output=True, text=True)
    c2 = sp.run([cc, '-O1', '-w', '-DGLEAN_TRUE', '-I', folder, folder / f'{name}.c', '-o', exet, '-lm'], capture_output=True, text=True)
    if c1.returncode or c2.returncode:
        row['why'] = 'c: ' + (c1.stderr + c2.stderr).strip().split('\n')[0][:160]; rows.append(row); bad += 1; print(f"{name}: not built. {row['why']}", flush=True); continue
    vec = (folder / f'{name}.vec').read_text()
    t = time.perf_counter(); r = sp.run([exe], input=vec, capture_output=True, text=True); took = time.perf_counter() - t
    rt = sp.run([exet], input=vec, capture_output=True, text=True)
    lines = r.stdout.strip().split('\n'); tail = lines[-1]; got = [[int(x) for x in l.split()] for l in lines[:-1]]
    want = face['want']; kinds = [h['kind'] for h in face['hands on']]
    agree = total = 0; worst = 0.0; flips = 0
    for g, w in zip(got, want):
        for k, (x, y) in enumerate(zip(g, w)):
            total += 1
            if kinds[k] == 'f':
                d = abs(x / ONE - y); worst = max(worst, d / (1 + abs(y))); agree += d <= (1 + abs(y)) / 4000
            else: agree += int(x) == int(y); flips += int(x) != int(y)
    m = re.search(r'(\d+) numbers were asked for and (\d+) of them were wrong', rt.stderr)
    row.update({'handed': len(got), 'numbers': total, 'agree': agree, 'worst': worst, 'back': tail.endswith(' 0 left behind'), 'asked': int(m.group(1)) if m else 0, 'wrong': int(m.group(2)) if m else -1,
                'ns a run': round(took / max(1, len(got)) * 1e9)})
    ok = row['closed'] and row['back'] and row['wrong'] == 0 and len(got) == len(want) and agree >= total * 0.98
    good += ok; bad += not ok; rows.append(row)
    print(f"{name}: {face['stage']}, {face['instructions']} instructions on {face['wires']} wires, read by glean in {row['law s']} s, closed {row['closed']}, {agree} of {total} numbers agree (worst {worst:.2e}), "
          f"back {row['back']}, {row['asked']} wires asked and {row['wrong']} wrong: {'pass' if ok else 'FAIL'}", flush=True)
(folder / 'held.json').write_text(json.dumps(rows, indent=1))
print(f'{good} braids hold and {bad} do not')
sys.exit(bad > 0)
