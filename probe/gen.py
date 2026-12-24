"""gen.py: the names the game's bindings ask for, as ids, as a table, and as a stub for each one probe.c does not answer itself."""
import re
C = {'I': 'int', 'J': 'i64', 'F': 'float', 'D': 'double', 'Z': 'u8', 'S': 'short', 'B': 'signed char'}
gl = []
for item in open('gl.txt').read().split():
    m = re.fullmatch(r'(\w+?)(!?)\(([A-Z]*)\)([A-Z])', item)
    gl.append(('gl' + m.group(1), m.group(3), m.group(4)))
glfw = open('glfw.txt').read().split()
src = open('probe.c').read()
own = set(re.findall(r'^[\w \*]+?\b(glfw[A-Z]\w+|gl[A-Z]\w+)\([^;{]*\)\s*\{', src, re.M))
names = [n for n, _, _ in gl] + glfw
with open('ids.h', 'w') as f:
    f.write('enum { ' + ', '.join('ID_' + n for n in names) + ', ID_COUNT };\n')
    f.write('static const char *const names[ID_COUNT] = { ' + ', '.join('"%s"' % n for n in names) + ' };\n')
quiet = {'glGetBufferSubData', 'glGetCompressedTexImage', 'glGetTexImage', 'glGetTransformFeedbackVarying'}
with open('stubs.h', 'w') as f:
    for n, args, ret in gl:
        if n in own:
            continue
        params = ', '.join('%s a%d' % (C[c], i) for i, c in enumerate(args)) or 'void'
        body = 'HIT(ID_%s);' % n
        if n.startswith('glGet') and args.endswith('J') and n not in quiet:
            wide = re.search(r'(i64v|ui64v|dv|Pointerv)$', n)
            body += ' if (a%d) *(%s *)a%d = 0;' % (len(args) - 1, 'i64' if wide else 'int', len(args) - 1)
            if ret != 'V':
                body += ' return 0;'
        elif ret != 'V':
            body = 'return (%s)HIT(ID_%s);' % ({'I': 'int', 'Z': 'u8', 'J': 'i64'}[ret], n)
        f.write('%s %s(%s) { %s }\n' % ({'V': 'void', 'I': 'int', 'Z': 'u8', 'J': 'i64'}[ret], n, params, body))
    for n in glfw:
        if n not in own:
            f.write('i64 %s(void) { return HIT(ID_%s); }\n' % (n, n))
    f.write('static void *const procs[ID_COUNT] = { ' + ', '.join('[ID_%s] = (void *)%s' % (n, n) for n, _, _ in gl) + ' };\n')
with open('probe.def', 'w') as f:
    f.write('LIBRARY softspace_probe\nEXPORTS\nwglGetProcAddress\n' + '\n'.join(glfw) + '\n')
with open('kernel32.def', 'w') as f:
    f.write('LIBRARY kernel32.dll\nEXPORTS\n' + '\n'.join(['CreateFileA', 'WriteFile', 'CloseHandle', 'QueryPerformanceCounter', 'QueryPerformanceFrequency', 'Sleep', 'VirtualAlloc', 'GetEnvironmentVariableA', 'CreateDirectoryA']) + '\n')
print(len(gl), 'gl', len(glfw), 'glfw,', len(own), 'answered here,', len(names) - len(own & set(names)), 'stubs')
