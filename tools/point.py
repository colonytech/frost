"""point.py NAME: how softpoint answers one of the window names, worked out from its source and from the seal of its world."""
import hashlib, json, os, re, subprocess as sp, sys
from pathlib import Path
root = Path(__file__).resolve().parents[1]
short = sys.argv[1]; name = 'glfw' + short
src = (root / 'native/softpoint.c').read_text()
def body(fn):
    m = re.search(r'^[\w \*]+?\b%s\([^;{]*\)\s*\{' % fn, src, re.M)
    if not m: return None
    i = m.end(); depth = 1
    while depth and i < len(src):
        depth += {'{': 1, '}': -1}.get(src[i], 0); i += 1
    return src[m.end():i]
hook = re.search(r'HOOK\(%s, \w+\)' % name, src)
b = 'hooks(' if hook else body(name)
if b is None:
    print(f'{short}: not answered: it is a stub'); sys.exit(1)
via = {'SET(': ['sets'], 'lay(': ['touches'], 'key_event(': ['presses', 'touches'], 'button_event(': ['clicks', 'touches'], 'point_event(': ['moves', 'touches'],
       'hand(': ['leaves'], 'take_pointer(': ['moves'], 'give_pointer(': ['moves'], 'glfwPollEvents(': ['tells', 'touches', 'leaves'], 'set_mode(': [], 'steer(': ['touches']}
laws = set(re.findall(r'\b(touches|leaves|presses|clicks|moves|sets|hooks|tells)\(', b))
for k, v in via.items():
    if k in b: laws |= set(v)
law = root / 'law/point.lean'
keep = root / '.build'; keep.mkdir(exist_ok=True)
cache = keep / ('point.seal.' + hashlib.sha256(law.read_bytes()).hexdigest()[:16] + '.json')
if not cache.exists():
    p = sp.run([os.environ.get('GLEAN', 'glean'), '--seal', str(law)], capture_output=True, text=True, timeout=600)
    if p.returncode: print(f'{short}: the world is refused'); sys.exit(1)
    cache.write_text(p.stdout)
seal = json.loads(cache.read_text())
have = {l['name'] for l in seal['laws']}
if not (seal['closed'] and seal['foreign'] == [] and laws <= have):
    print(f'{short}: answered, and the world is not closed or lacks {sorted(laws - have)}'); sys.exit(1)
how = ', '.join(sorted(laws)) if laws else ('reading the registers' if 'W.' in b else 'the machine alone')
print(f'{short}: answered, by {how}, world closed')
