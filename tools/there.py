#!/usr/bin/env python3
"""there.py DIR JAVA: on the machine the game is played on, every braid is held against that machine's own java.

DIR holds ask.txt and plan.txt as engine.py left them, Ask.class, frost-hold and frost-true built for this machine by
engine.py port, and game/ as fetch.py left it there. the java machine of that machine is asked every method, each braid is
handed the same numbers, and the answers are laid side by side to the last bit. then every braid is run with every number the
theorem asks for looked at. it needs nothing but python, and it runs below the priority of whatever else the machine is doing."""
import json, os, platform, re, subprocess as sp, sys, time
from pathlib import Path

d = Path(sys.argv[1]).resolve(); java = sys.argv[2]; exe = '.exe' if os.name == 'nt' else ''; t0 = time.time()
low = {'creationflags': 0x4000} if os.name == 'nt' else {}
jars = [d / 'game/client.jar'] + sorted((d / 'game/libraries').rglob('*.jar')); (d / 'cp.txt').write_text('\n'.join(map(str, jars)) + '\n')
plan = [int(x) for x in (d / 'plan.txt').read_text().split()]; total = sum(plan)

def one(x, t):
    """what is no number has one pattern"""
    if t == 'F' and x & 0x7f800000 == 0x7f800000 and x & 0x7fffff: return 0x7fc00000
    if t == 'D' and x & 0x7ff0000000000000 == 0x7ff0000000000000 and x & 0xfffffffffffff: return 0x7ff8000000000000
    return x

said = {}; start = 0; woke = []
while start < total:                                                                      # a method that stops the java machine is stepped over, and the machine is asked again from the next
    (d / 'said.txt').write_text('')
    try: sp.run([java, '-cp', str(d), '-Xmx3g', '-Xss8m', '-Djava.awt.headless=true', '--add-exports', 'java.base/jdk.internal.misc=ALL-UNNAMED', 'Ask', str(d / 'cp.txt'), str(d / 'ask.txt'), str(d / 'said.txt'), str(start)],
                stdout=sp.DEVNULL, stderr=sp.DEVNULL, timeout=1800, cwd=d, **low)
    except sp.TimeoutExpired: pass
    last = start - 1
    with open(d / 'said.txt') as f:
        for line in f:
            p = line.split()
            if not p: continue
            if p[0] == 'E': said[int(p[1])] = p[2] if len(p) > 2 else 'E'; last = max(last, int(p[1]))
            elif p[0] == 'W' and not start: woke.append(' '.join(p[1:]))
            elif p[0] in ('R', 'X'): said.setdefault(int(p[1]), []).append((p[0] == 'R', p[2:])); last = max(last, int(p[1]))
    if last + 1 < total: said[last + 1] = 'StoppedTheMachine'
    start = last + 2
answered = sum(1 for v in said.values() if isinstance(v, list))
print(f'asked of the java machine here in {time.time() - t0:.0f} s: {answered} of {total} answered; ' + ', '.join(woke), flush=True)

new = lambda: {'written': 0, 'held': 0, 'numbers': 0, 'agree': 0, 'parted': 0}
tally = {'numbers': new(), 'things': new()}; back = asked = wrong = unwoken = 0; why = {}; parted = []
def world(w, ms):
    global back, asked, wrong, unwoken
    lines = []; rows = []
    for j, m in enumerate(ms):
        s = said.get(m['i'])
        if not isinstance(s, list) or len(s) != len(m['vec']): unwoken += 1; k = s if isinstance(s, str) else 'stopped'; why[k] = why.get(k, 0) + 1; continue
        ns = m['ins'].count('s')
        for v, (ok, vals) in zip(m['vec'], s):
            stat = iter(vals[:ns]); nums = iter(v); lines.append(f'{j} ' + ' '.join(next(stat) if q == 's' else next(nums) for q in m['ins'])); rows.append((m, ok, vals[ns:]))
    if not lines: return
    text = '\n'.join(lines) + '\n'
    r = sp.run([str(d / f'frost-hold{exe}'), str(w)], input=text, capture_output=True, text=True, **low); rt = sp.run([str(d / f'frost-true{exe}'), str(w)], input=text, capture_output=True, text=True, **low)
    out = r.stdout.strip().split('\n'); n = re.findall(r'(\d+) numbers were asked for and (\d+) of them were wrong', rt.stderr)
    asked += sum(int(a) for a, _ in n); wrong += sum(int(b) for _, b in n) if n else 1
    came = out[-1].endswith(' 0 left behind') and rt.stdout == r.stdout; fine = {}
    for (m, ok, jv), line in zip(rows, out[:-1]):
        o = [int(v) for v in line.split()[1:]]; t = tally[m['kind']]; good = True
        if not ok: t['numbers'] += 1; good = o[0] != 0; t['agree'] += good
        else:
            b = 1
            for (k, ty), x in zip(m['spec'], jv):
                if k in ('rn', 'ri', 'rc'): g1 = x == '1'
                else: g1 = x != 'N' and o[0] == 0 and one(o[b], ty) == int(x); b += 1
                t['numbers'] += 1; t['agree'] += g1; good &= g1
            if not m['spec']: t['numbers'] += 1; good = o[0] == 0; t['agree'] += good
        fine[m['i']] = fine.get(m['i'], True) and good
    for m in ms:
        if m['i'] in fine:
            t = tally[m['kind']]; t['written'] += 1; t['held'] += fine[m['i']]; t['parted'] += not fine[m['i']]; back += came
            if not fine[m['i']] and len(parted) < 8: parted.append((w, ms.index(m)))

w = 0; ms = []; cur = None
with open(d / 'ask.txt') as f:
    for line in f:
        c = line[0]
        if c == 'M':
            if cur is not None and len(ms) == plan[w]: world(w, ms); w += 1; ms = []
            h = line.split(); cur = {'i': int(h[1]), 'static': h[5] == 'S', 'things': int(h[6]), 'ins': [], 'spec': [], 'vec': []}; ms.append(cur)
        elif c == 'I': cur['ins'].append(line.split()[1])
        elif c == 'O': p = line.split(); cur['spec'].append((p[1], p[-1]))
        elif c == 'V':
            if not cur['vec']: cur['kind'] = 'numbers' if cur['static'] and not cur['things'] and [k for k, _ in cur['spec']] == ['r'] else 'things'
            cur['vec'].append(line.split()[1:])
if ms: world(w, ms)
a = tally['numbers']; t = tally['things']; n = a['written'] + t['written']
face = {'machine': platform.machine(), 'system': platform.system() + ' ' + platform.release(), 'java': sp.run([java, '-version'], capture_output=True, text=True).stderr.split('\n')[0], 'worlds': len(plan), 'methods': total,
        'held': tally, 'back': back, 'asked': asked, 'wrong': wrong, 'not woken alone': why, 'seconds': round(time.time() - t0)}
(d / 'there.json').write_text(json.dumps(face, indent=1) + '\n')
for w_, j in parted: print(f'  parted: world {w_} law {j}', flush=True)
print(f"there: {face['system']} on {face['machine']}, {face['java']}")
print(f"hold: {a['held']} of {a['written']} hold, {a['agree']} of {a['numbers']} numbers the same as the java machine's to the last bit, {a['parted']} parted")
print(f"things: {t['held']} of {t['written']} hold, {t['agree']} of {t['numbers']} numbers the same as the java machine's to the last bit, {t['parted']} parted")
print(f"back: {back} of {n} come back to nothing, {asked} wires looked at and {wrong} wrong")
