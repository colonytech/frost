"""gen_point.py: a stub for every window name softpoint.c does not answer itself, the list of what the library gives out, and what it takes in from the system."""
import re
from pathlib import Path
root = Path(__file__).resolve().parents[1]
names = (root / 'probe/glfw.txt').read_text().split()
src = (root / 'native/softpoint.c').read_text()
own = set(re.findall(r'^[\w \*]+?\b(glfw[A-Z]\w+)\([^;{]*\)\s*\{', src, re.M)) | set(re.findall(r'HOOK\((glfw\w+)', src))
(root / 'native/pointstubs.h').write_text(''.join('i64 %s(void) { return 0; }\n' % n for n in names if n not in own))
(root / 'native/softpoint.def').write_text('LIBRARY softpoint\nEXPORTS\n' + '\n'.join(names) + '\n')
lib = None; takes = {}
for line in src.splitlines():
    m = re.match(r'/\* (kernel32|user32|gdi32)', line)
    if m: lib = m.group(1)
    for f in re.findall(r'IMP [\w \*]+?\b(\w+)\(', line):
        takes.setdefault('opengl32' if f.startswith('wgl') else lib, []).append(f)
for l, fs in takes.items():
    (root / f'native/{l}.def').write_text(f'LIBRARY {l}.dll\nEXPORTS\n' + '\n'.join(fs) + '\n')
print(len(own & set(names)), 'answered,', len(names) - len(own & set(names)), 'stubs;', ', '.join(f'{l} {len(f)}' for l, f in takes.items()))
