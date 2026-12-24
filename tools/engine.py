#!/usr/bin/env python3
"""engine.py WORD: the game's engine, read from its bytecode and written as braids in glean.

    make      read every class the game and its libraries hold, write every method that can be written yet as a braid, have
              glean read the braids, and hold each against the java machine itself on numbers handed to both
    census    one line: what the engine is made of
    read      one line: how much of it is written as braids
    hold      one line: how the braids agree with the java machine
    back      one line: every braid run backwards, and its wires
    things    one line: the methods that read and write the things they are handed
    needs     what the rest waits for, by the word it waits for
    port T    every world joined into two programs for the machine T names, to be held there by there.py against that machine's own java

a method is run once on names in place of numbers. every number it makes is given a wire and every instruction becomes a braid
onto that wire. a choice becomes both ways, with the one taken read at the end. a loop is laid out turn by turn. a call is laid
in where it is made, down into java's own library. where the method would have stopped with an error, a wire says so. what the
method hands back is read off its wire and the braid is undone, so the wires are nothing again.

a thing a method is handed is laid as its places. a place read is a number handed in, a place written is handed on at the end, and
a thing made inside the method is laid on wires. each thing is laid as one kind, the kind its name can be made as, and things
handed in are different things, none of them nothing. the java machine is handed things laid the same way.

what is kept of the game is its counts. no class, name or instruction of it is written into this repository."""
import concurrent.futures as cf, json, os, platform, random, re, struct, subprocess as sp, sys, time, zipfile
from pathlib import Path

sys.setrecursionlimit(20000)
root = Path(__file__).resolve().parents[1]; game = root / '.build/game'; work = root / '.build/engine'; kept = root / 'trace/engine.json'
JDK = Path(os.environ.get('JDK', Path.home() / '.local/share/jdk-21')); GLEAN = os.environ.get('GLEAN', 'glean'); CC = os.environ.get('CC', 'cc')
EXIT = -1; CAP = 64; K = 32; PRIM = 'ZBCSIJFD'
class No(Exception): pass
class Cls: __slots__ = ('name', 'sup', 'ifs', 'flags', 'cp', 'fields', 'methods')
class Meth: __slots__ = ('cls', 'name', 'desc', 'flags', 'code', 'nloc', 'catches', 'cfg', 'size')

# ---------------------------------------------------------------- the classes as they are shipped
def read_class(b):
    U2 = struct.Struct('>H').unpack_from; U4 = struct.Struct('>I').unpack_from
    if b[:4] != b'\xca\xfe\xba\xbe': raise No('shape')
    n = U2(b, 8)[0]; cp = [None] * n; o = 10; i = 1
    while i < n:
        t = b[o]
        if t == 1: l = U2(b, o + 1)[0]; cp[i] = b[o + 3:o + 3 + l].decode('utf-8', 'replace'); o += 3 + l
        elif t == 3 or t == 4: cp[i] = (t, struct.unpack_from('>i', b, o + 1)[0]); o += 5
        elif t == 5 or t == 6: cp[i] = (t, struct.unpack_from('>q', b, o + 1)[0]); o += 9; i += 1
        elif t in (7, 8, 16, 19, 20): cp[i] = (t, U2(b, o + 1)[0]); o += 3
        elif t in (9, 10, 11, 12, 17, 18): cp[i] = (t, U2(b, o + 1)[0], U2(b, o + 3)[0]); o += 5
        elif t == 15: cp[i] = (t, b[o + 1], U2(b, o + 2)[0]); o += 4
        else: raise No('shape')
        i += 1
    c = Cls(); c.cp = cp; c.flags = U2(b, o)[0]; c.name = cp[cp[U2(b, o + 2)[0]][1]]; s = U2(b, o + 4)[0]; c.sup = cp[cp[s][1]] if s else None
    k = U2(b, o + 6)[0]; c.ifs = [cp[cp[U2(b, o + 8 + 2 * j)[0]][1]] for j in range(k)]; o += 8 + 2 * k; c.fields = {}; c.methods = {}
    for kind in (0, 1):
        cnt = U2(b, o)[0]; o += 2
        for _ in range(cnt):
            fl = U2(b, o)[0]; nm = cp[U2(b, o + 2)[0]]; ds = cp[U2(b, o + 4)[0]]; na = U2(b, o + 6)[0]; o += 8; const = None; code = None
            for _ in range(na):
                an = cp[U2(b, o)[0]]; al = U4(b, o + 2)[0]; body = o + 6; o = body + al
                if kind == 0 and an == 'ConstantValue': const = cp[U2(b, body)[0]]
                elif kind == 1 and an == 'Code': code = body
            if kind == 0: c.fields[(nm, ds)] = (fl, const)
            else:
                m = Meth(); m.cls = c; m.name = nm; m.desc = ds; m.flags = fl; m.cfg = None; m.code = None; m.nloc = 0; m.catches = 0; m.size = 0
                if code is not None: cl = U4(b, code + 4)[0]; m.nloc = U2(b, code + 2)[0]; m.code = b[code + 8:code + 8 + cl]; m.catches = U2(b, code + 8 + cl)[0]
                c.methods[(nm, ds)] = m
    return c

class World:
    def __init__(s): s.where = {}; s.zips = {}; s.cls = {}; s.subs = {}
    def add(s, path, group, prefix=''):
        z = s.zips[path] = zipfile.ZipFile(path)
        for n in z.namelist():
            if n.endswith('.class') and n.startswith(prefix) and 'META-INF' not in n and not n.endswith('-info.class'):
                k = n[len(prefix):-6]
                if k not in s.where: s.where[k] = (path, n); group.add(k)
    def get(s, name):
        c = s.cls.get(name)
        if c is None:
            w = s.where.get(name)
            if w is None: raise No('missing')
            c = s.cls[name] = read_class(s.zips[w[0]].read(w[1]))
        return c
    def concrete(s, name):
        """the kinds of thing a name can be made as, up to two: one is an answer, two is a question"""
        out = []; todo = [name]; seen = set()
        while todo and len(out) < 2:
            n = todo.pop()
            if n in seen: continue
            seen.add(n)
            try: c = s.get(n)
            except No: continue
            if not c.flags & 0x0600: out.append(n)
            todo += s.subs.get(n, [])
        return out
    def method(s, cn, name, desc):
        while cn:
            c = s.get(cn); m = c.methods.get((name, desc))
            if m: return m
            cn = c.sup
        raise No('missing')
    def field(s, cn, name, desc):
        todo = [cn]
        while todo:
            c = s.get(todo.pop(0)); f = c.fields.get((name, desc))
            if f: return c, f
            todo += c.ifs + ([c.sup] if c.sup else [])
        raise No('missing')

def sig(d):
    ps = []; i = 1
    while d[i] != ')':
        j = i
        while d[j] == '[': j += 1
        if d[j] == 'L': j = d.index(';', j)
        ps.append(d[i:j + 1]); i = j + 1
    return ps, d[i + 1:]
T = lambda p: p if p in 'JFD' else 'I'

LEN = [1] * 256
for _o in (0x10, 0x12, *range(0x15, 0x1a), *range(0x36, 0x3b), 0xa9, 0xbc): LEN[_o] = 2
for _o in (0x11, 0x13, 0x14, 0x84, *range(0x99, 0xa9), *range(0xb2, 0xb9), 0xbb, 0xbd, 0xc0, 0xc1, 0xc6, 0xc7): LEN[_o] = 3
LEN[0xc5] = 4
for _o in (0xb9, 0xba, 0xc8, 0xc9): LEN[_o] = 5
for _o in (0xaa, 0xab, 0xc4): LEN[_o] = 0
FAMS = ['objects', 'rows', 'closures', 'locks', 'throws', 'writes', 'calls', 'fractions']
FAM = [0] * 256
for _o in (0x01, 0x19, *range(0x2a, 0x2e), 0x3a, *range(0x4b, 0x4f), 0xa5, 0xa6, 0xb0, 0xb4, 0xb6, 0xb7, 0xb9, 0xbb, 0xc0, 0xc1, 0xc6, 0xc7): FAM[_o] |= 1
for _o in (*range(0x2e, 0x36), *range(0x4f, 0x57), 0xbc, 0xbd, 0xbe, 0xc5): FAM[_o] |= 2
FAM[0xba] |= 4; FAM[0xc2] |= 8; FAM[0xc3] |= 8; FAM[0xbf] |= 16; FAM[0xb3] |= 32; FAM[0xb5] |= 32; FAM[0xb8] |= 64
for _o in (0x0b, 0x0c, 0x0d, 0x0e, 0x0f, 0x17, 0x18, *range(0x22, 0x2a), 0x62, 0x63, 0x66, 0x67, 0x6a, 0x6b, 0x6e, 0x6f, 0x72, 0x73, 0x76, 0x77, *range(0x86, 0x91), *range(0x95, 0x99)): FAM[_o] |= 128

def scan(code):
    """how many instructions, and which kinds of word they use"""
    pc = 0; n = len(code); cnt = 0; fam = 0
    while pc < n:
        op = code[pc]; cnt += 1; fam |= FAM[op]; l = LEN[op]
        if l: pc += l
        elif op == 0xaa: p = (pc + 4) & ~3; lo, hi = struct.unpack_from('>ii', code, p + 4); pc = p + 12 + 4 * (hi - lo + 1)
        elif op == 0xab: p = (pc + 4) & ~3; pc = p + 8 + 8 * struct.unpack_from('>i', code, p + 4)[0]
        else: pc += 6 if code[pc + 1] == 0x84 else 4
    return cnt, fam

def cfg(m):
    """the instructions, the runs of them between choices, where each run goes, and where the ways of a choice meet again"""
    code = m.code; n = len(code); ins = {}; pc = 0; lead = {0}; I4 = struct.Struct('>i').unpack_from
    while pc < n:
        op = code[pc]; l = LEN[op]; a = None
        if l == 2: a = code[pc + 1]
        elif l == 3:
            a = (code[pc + 1] << 8) | code[pc + 2]
            if op == 0x84: a = (code[pc + 1], code[pc + 2] - 256 if code[pc + 2] > 127 else code[pc + 2])
            elif 0x99 <= op <= 0xa8 or op in (0xc6, 0xc7): a = pc + (a - 65536 if a > 32767 else a)
        elif l == 5:
            a = (code[pc + 1] << 8) | code[pc + 2]
            if op in (0xc8, 0xc9): a = pc + I4(code, pc + 1)[0]
        elif l == 0:
            if op == 0xc4:
                op = code[pc + 1]
                if op == 0x84: a = (struct.unpack_from('>H', code, pc + 2)[0], struct.unpack_from('>h', code, pc + 4)[0]); l = 6
                else: a = struct.unpack_from('>H', code, pc + 2)[0]; l = 4
            else:
                p = (pc + 4) & ~3; d = pc + I4(code, p)[0]
                if op == 0xaa:
                    lo, hi = struct.unpack_from('>ii', code, p + 4); a = (d, [(lo + i, pc + I4(code, p + 12 + 4 * i)[0]) for i in range(hi - lo + 1)]); l = p + 12 + 4 * (hi - lo + 1) - pc
                else:
                    k = I4(code, p + 4)[0]; a = (d, [(I4(code, p + 8 + 8 * i)[0], pc + I4(code, p + 12 + 8 * i)[0]) for i in range(k)]); l = p + 8 + 8 * k - pc
        if op in (0xa8, 0xa9, 0xc9): raise No('old')
        ins[pc] = (op, a, pc + l)
        if 0x99 <= op <= 0xa6 or op in (0xc6, 0xc7): lead |= {a, pc + l}
        elif op in (0xa7, 0xc8): lead |= {a, pc + l}
        elif op in (0xaa, 0xab): lead |= {a[0], pc + l} | {t for _, t in a[1]}
        elif 0xac <= op <= 0xb1 or op == 0xbf: lead.add(pc + l)
        pc += l
    order = sorted(p for p in lead if p in ins); blocks = {}; succ = {}
    for i, b in enumerate(order):
        end = order[i + 1] if i + 1 < len(order) else n; pcs = []; p = b
        while p < end: pcs.append(p); p = ins[p][2]
        blocks[b] = pcs; op, a, nxt = ins[pcs[-1]]
        if 0x99 <= op <= 0xa6 or op in (0xc6, 0xc7): succ[b] = [a, nxt]
        elif op in (0xa7, 0xc8): succ[b] = [a]
        elif op in (0xaa, 0xab): succ[b] = [a[0]] + [t for _, t in a[1]]
        elif 0xac <= op <= 0xb1 or op == 0xbf: succ[b] = [EXIT]
        else: succ[b] = [nxt]
    seen = set(); todo = [0]
    while todo:
        b = todo.pop()
        if b in seen or b == EXIT: continue
        if b not in blocks: raise No('shape')
        seen.add(b); todo += succ[b]
    if len(seen) > 400: raise No('long')
    nodes = sorted(seen); full = set(nodes) | {EXIT}; pd = {b: full for b in nodes}; pd[EXIT] = {EXIT}; changed = True
    while changed:
        changed = False
        for b in reversed(nodes):
            new = set.intersection(*[pd[x] for x in succ[b]]) | {b}
            if new != pd[b]: pd[b] = new; changed = True
    ipd = {}
    for b in nodes:
        rest = pd[b] - {b}; d = [x for x in rest if len(pd[x]) == len(rest)]
        if EXIT not in rest or len(d) != 1: raise No('turns')
        ipd[b] = d[0]
    return ins, blocks, succ, ipd

# ---------------------------------------------------------------- the numbers a method makes, each made once
W32 = lambda x: ((x + 0x80000000) & 0xffffffff) - 0x80000000
W64 = lambda x: ((x + (1 << 63)) & ((1 << 64) - 1)) - (1 << 63)
def tdiv(a, b): q = abs(a) // abs(b); return q if (a < 0) == (b < 0) else -q
FOLD = {'iadd': lambda a, b: W32(a + b), 'isub': lambda a, b: W32(a - b), 'imul': lambda a, b: W32(a * b), 'ineg': lambda a: W32(-a),
        'idiv': lambda a, b: None if b == 0 else W32(tdiv(a, b)), 'irem': lambda a, b: None if b == 0 else a - tdiv(a, b) * b,
        'ishl': lambda a, b: W32(a << (b & 31)), 'ishr': lambda a, b: a >> (b & 31), 'iushr': lambda a, b: W32((a & 0xffffffff) >> (b & 31)),
        'and': lambda a, b: a & b, 'or': lambda a, b: a | b, 'xor': lambda a, b: a ^ b,
        'ladd': lambda a, b: W64(a + b), 'lsub': lambda a, b: W64(a - b), 'lmul': lambda a, b: W64(a * b), 'lneg': lambda a: W64(-a),
        'ldiv': lambda a, b: None if b == 0 else W64(tdiv(a, b)), 'lrem': lambda a, b: None if b == 0 else a - tdiv(a, b) * b,
        'lshl': lambda a, b: W64(a << (b & 63)), 'lshr': lambda a, b: a >> (b & 63), 'lushr': lambda a, b: W64((a & ((1 << 64) - 1)) >> (b & 63)),
        'copy': lambda a: a, 'l2i': W32, 'i2b': lambda a: ((a + 128) & 255) - 128, 'i2c': lambda a: a & 65535, 'i2s': lambda a: ((a + 32768) & 65535) - 32768,
        'lcmp': lambda a, b: (a > b) - (a < b), 'eq': lambda a, b: int(a == b), 'ne': lambda a, b: int(a != b), 'lt': lambda a, b: int(a < b),
        'le': lambda a, b: int(a <= b), 'gt': lambda a, b: int(a > b), 'ge': lambda a, b: int(a >= b)}
E = {'iadd': 'wrap({0} + {1})', 'isub': 'wrap({0} - {1})', 'imul': 'wrap({0} * {1})', 'ineg': 'wrap(0 - {0})', 'idiv': 'idiv({0}, {1})', 'irem': 'irem({0}, {1})',
     'ishl': 'wrap(shll({0}, {1} & 31))', 'ishr': '{0} >> ({1} & 31)', 'iushr': 'wrap(({0} & 4294967295) >> ({1} & 31))', 'and': '{0} & {1}', 'or': '{0} | {1}', 'xor': '{0} ^ {1}',
     'ladd': 'addl({0}, {1})', 'lsub': 'subl({0}, {1})', 'lmul': 'mull({0}, {1})', 'lneg': 'subl(0, {0})', 'ldiv': '{1} == (-1) ? subl(0, {0}) : ldiv({0}, {1})', 'lrem': 'lrem({0}, {1})',
     'lshl': 'shll({0}, {1})', 'lshr': '{0} >> ({1} & 63)', 'lushr': 'shrl({0}, {1})', 'copy': '{0}', 'l2i': 'wrap({0})', 'i2b': '(({0} + 128) & 255) - 128', 'i2c': '{0} & 65535',
     'i2s': '(({0} + 32768) & 65535) - 32768', 'lcmp': 'cmp({0}, {1})', 'eq': '{0} == {1}', 'ne': '{0} != {1}', 'lt': '{0} < {1}', 'le': '{0} <= {1}', 'gt': '{0} > {1}', 'ge': '{0} >= {1}',
     'sel': '{0} ? {1} : {2}', 'fneg': '{0} ^ (-2147483648)', 'dneg': 'muld({0}, (-4616189618054758400))', 'fcmpl': 'lo(cmpf({0}, {1}))', 'fcmpg': 'hi(cmpf({0}, {1}))',
     'dcmpl': 'lo(cmpd({0}, {1}))', 'dcmpg': 'hi(cmpd({0}, {1}))', 'sqrtd': 'sqrtd({0})', 'fmaf': 'fmaf({0}, {1}, {2})', 'fmad': 'fmad({0}, {1}, {2})'}
for _k in ('add', 'sub', 'mul', 'div', 'rem'): E['f' + _k] = _k + 'f({0}, {1})'; E['d' + _k] = _k + 'd({0}, {1})'
for _k, _v in (('i2f', 'itof'), ('i2d', 'itod'), ('l2f', 'ltof'), ('l2d', 'ltod'), ('f2i', 'ftoi'), ('f2l', 'ftol'), ('f2d', 'ftod'), ('d2i', 'dtoi'), ('d2l', 'dtol'), ('d2f', 'dtof')): E[_k] = _v + '({0})'
FNS = ['wrap(x) = ((x + 2147483648) & 4294967295) - 2147483648', 'idiv(x, y) = y == 0 ? 0 : (((x / y) + 2147483648) & 4294967295) - 2147483648',
       'irem(x, y) = y == 0 ? 0 : x % y', 'ldiv(x, y) = y == 0 ? 0 : x / y', 'lrem(x, y) = y == 0 ? 0 : (y == (-1) ? 0 : x % y)',
       'cmp(x, y) = x < y ? (-1) : (x > y ? 1 : 0)', 'lo(c) = c == 2 ? (-1) : c', 'hi(c) = c == 2 ? 1 : c']
CONV = {0x85: ('copy', 'J'), 0x86: ('i2f', 'F'), 0x87: ('i2d', 'D'), 0x88: ('l2i', 'I'), 0x89: ('l2f', 'F'), 0x8a: ('l2d', 'D'), 0x8b: ('f2i', 'I'), 0x8c: ('f2l', 'J'),
        0x8d: ('f2d', 'D'), 0x8e: ('d2i', 'I'), 0x8f: ('d2l', 'J'), 0x90: ('d2f', 'F'), 0x91: ('i2b', 'I'), 0x92: ('i2c', 'I'), 0x93: ('i2s', 'I')}
SAME = {('java/lang/Float', 'floatToRawIntBits', '(F)I'): 'I', ('java/lang/Float', 'intBitsToFloat', '(I)F'): 'F',
        ('java/lang/Double', 'doubleToRawLongBits', '(D)J'): 'J', ('java/lang/Double', 'longBitsToDouble', '(J)D'): 'D'}
CURVES = set('sin cos tan asin acos atan atan2 exp log log10 pow cbrt hypot sinh cosh tanh expm1 log1p IEEEremainder'.split())
CMP = ('eq', 'ne', 'lt', 'ge', 'gt', 'le')

class Graph:
    def __init__(s): s.n = []; s.memo = {}; s.kind = {}
    def mk(s, op, ty, *a):
        k = (op, ty, a); i = s.memo.get(k)
        if i is None:
            i = s.memo[k] = len(s.n); s.n.append(k)
            if i > 60000: raise No('long')
        return i
    def c(s, ty, v): return s.mk('c', ty, v)
    def isc(s, i): return s.n[i][0] == 'c'
    def bit(s, i):
        """whether a number can only be nothing or one"""
        op, ty, a = s.n[i]
        if op == 'c': return a[0] in (0, 1)
        if op == 'in': return s.kind.get(i) == 'Z'
        if op in CMP: return True
        if op == 'sel': return s.bit(a[1]) and s.bit(a[2])
        if op == 'and': return s.bit(a[0]) or s.bit(a[1])
        return op in ('or', 'xor') and s.bit(a[0]) and s.bit(a[1])
    def val(s, i): return s.n[i][2][0]
    def ty(s, i): return s.n[i][1]
    def op(s, name, ty, *a):
        f = FOLD.get(name)
        if f and all(s.n[x][0] == 'c' for x in a):
            r = f(*[s.n[x][2][0] for x in a])
            if r is not None: return s.c(ty, r)
        if name == 'sel':
            c, x, y = a
            if s.isc(c): return x if s.val(c) else y
            if x == y: return x
        elif name in ('i2b', 'i2c', 'i2s') and (s.n[a[0]][0] == name or s.kind.get(a[0]) == 'BCS'[('i2b', 'i2c', 'i2s').index(name)]): return a[0]
        elif name == 'or':
            x, y = a
            if x == y or (s.isc(y) and s.val(y) == 0): return x
            if s.isc(x) and s.val(x) == 0: return y
        return s.mk(name, ty, *a)

class Ref:
    """a thing: the kind it is, and either where it was handed in or that it was made here"""
    __slots__ = ('cls', 'id', 'k', 'opaque')
    def __init__(s, cls, id, k=None, opaque=False): s.cls = cls; s.id = id; s.k = k; s.opaque = opaque
NULL = Ref(None, -1); BAD = object()

class Frame:
    __slots__ = ('loc', 'stk', 'ret', 'fell', 'heap')
    def copy(s):
        f = Frame(); f.loc = s.loc[:]; f.stk = s.stk[:]; f.ret = s.ret; f.fell = s.fell; f.heap = {k: v.copy() for k, v in s.heap.items()}; return f

class Interp:
    def __init__(s, world): s.w = world; s.g = Graph(); s.ins = []; s.budget = 8000; s.chain = []; s.things = []; s.objs = {}; s.firsts = {}; s.wrote = {}; s.ids = 0
    def ty(s, v): return 'A' if isinstance(v, Ref) else s.g.ty(v)
    def arg(s, ty, what):
        s.ins.append(what); n = s.g.mk('in', ty, len(s.ins) - 1)
        if what[-1] in 'ZBCS': s.g.kind[n] = what[-1]
        return n
    def narrow(s, v, d):
        """a number put where a smaller kind is kept is cut to that kind, as the java machine cuts it"""
        if d == 'Z': return v if s.g.bit(v) else s.g.op('and', 'I', v, s.g.c('I', 1))
        return s.g.op({'B': 'i2b', 'C': 'i2c', 'S': 'i2s'}[d], 'I', v) if d in 'BCS' else v
    def fresh(s, cls, k=None, opaque=False): s.ids += 1; r = s.objs[s.ids] = Ref(cls, s.ids, k, opaque); return r
    def thing(s, how, cls):
        if len(s.things) > 24: raise No('long')
        s.things.append((how, cls)); return s.fresh(cls, len(s.things) - 1)
    def lay(s, name, m=None):
        """the kind of thing laid for a name: itself if it can be made, or the one kind there is of it"""
        if name[0] == '[': raise No('rows')
        if name == 'java/lang/String': raise No('strings')
        if s.w.get(name).flags & 0x0600:
            kinds = s.w.concrete(name)
            if len(kinds) != 1: raise No('kinds')
            name = kinds[0]
        if m is not None and s.virtual(name, m.name, m.desc) is not m: raise No('kinds')
        return name
    def first(s, id, key):
        """what a place holds before anything is written to it"""
        v = s.firsts.get((id, key))
        if v is None:
            fd = key[2]
            if id == 0 or s.objs[id].k is not None:
                if fd in PRIM: v = s.arg(T(fd), ('static',) + key if id == 0 else ('field', s.objs[id].k) + key)
                elif id == 0: raise No('held things')
                else: v = s.thing(('field', s.objs[id].k) + key, s.lay(fd[1:-1] if fd[0] == 'L' else fd))
            else: v = s.g.c(T(fd), 0) if fd in PRIM else NULL
            s.firsts[(id, key)] = v
        return v
    def read(s, f, id, key):
        h = f.heap.get(id)
        if h is not None and key in h:
            if h[key] is BAD: raise No('either')
            return h[key]
        return s.first(id, key)
    def virtual(s, cn, mn, md):
        seen = []
        while cn:
            c = s.w.get(cn); m = c.methods.get((mn, md)); seen.append(c)
            if m and not m.flags & 0x0408: return m
            cn = c.sup
        todo = [i for c in seen for i in c.ifs]
        while todo:
            c = s.w.get(todo.pop(0)); m = c.methods.get((mn, md))
            if m and not m.flags & 0x0408 and m.code is not None: return m
            todo += c.ifs
        raise No('shape')
    def sub(s, cn, target):
        todo = [cn]
        while todo:
            n = todo.pop()
            if n == target: return True
            c = s.w.get(n); todo += c.ifs + ([c.sup] if c.sup else [])
        return False
    def call(s, m, args, heap):
        if m.code is None: raise No('native' if m.flags & 0x100 else 'shape')
        if m.catches: raise No('catches')
        key = (m.cls.name, m.name, m.desc)
        if key in s.chain: raise No('calls itself')
        if len(s.chain) > 24: raise No('long')
        if m.cfg is None:
            try: m.cfg = cfg(m)
            except No as e: m.cfg = str(e)
        if isinstance(m.cfg, str): raise No(m.cfg)
        s.chain.append(key); f = Frame(); f.loc = [None] * (m.nloc + 2); f.stk = []; f.ret = None; f.fell = s.g.c('I', 0); f.heap = heap; i = 0
        for a in args: f.loc[i] = a; i += 2 if s.ty(a) in 'JD' else 1
        f = s.run(m, 0, f, EXIT, 0); s.chain.pop()
        return f.ret, f.fell, f.heap
    def merge(s, c, a, b, f):
        g = s.g
        if len(a.stk) != len(b.stk): raise No('shape')
        def one(x, y):
            if x is BAD or y is BAD: return None
            if x is y or (x == y and not isinstance(x, Ref)): return x
            if x is None or y is None or isinstance(x, Ref) or isinstance(y, Ref) or g.ty(x) != g.ty(y): return None
            return g.op('sel', g.ty(x), c, x, y)
        f.loc = [one(x, y) for x, y in zip(a.loc, b.loc)]; f.stk = [one(x, y) for x, y in zip(a.stk, b.stk)]
        if None in f.stk: raise No('either')
        if a.ret is None or b.ret is None: f.ret = a.ret if b.ret is None else b.ret
        else:
            f.ret = one(a.ret, b.ret)
            if f.ret is None: raise No('either')
        f.fell = one(a.fell, b.fell); f.heap = {}
        for id in a.heap.keys() | b.heap.keys():
            x = a.heap.get(id, {}); y = b.heap.get(id, {}); d = f.heap[id] = {}
            for key in x.keys() | y.keys():
                v = one(x[key] if key in x else s.first(id, key), y[key] if key in y else s.first(id, key)); d[key] = BAD if v is None else v
    def run(s, m, pc, f, stop, depth):
        g = s.g; ipd = m.cfg[3]
        while pc != stop:
            if pc == EXIT: raise No('shape')
            s.budget -= 1
            if s.budget < 0: raise No('long')
            kind, x = s.block(m, pc, f)
            if kind == 'go': pc = x
            elif kind == 'end': pc = EXIT
            elif kind == 'if':
                c, t, e = x
                if g.isc(c): pc = t if g.val(c) else e; continue
                if depth >= CAP: raise No('turns')
                j = ipd[pc]; a = s.run(m, t, f.copy(), j, depth + 1); b = s.run(m, e, f.copy(), j, depth + 1); s.merge(c, a, b, f); pc = j
            else:
                key, (d, cases) = x
                if g.isc(key): pc = dict(cases).get(g.val(key), d); continue
                if depth >= CAP: raise No('turns')
                j = ipd[pc]; by = {}
                for v, t in cases:
                    if t != d: by.setdefault(t, []).append(v)
                r = s.run(m, d, f.copy(), j, depth + 1)
                for t, vs in by.items():
                    c = g.c('I', 0)
                    for v in vs: c = g.op('or', 'I', c, g.op('eq', 'I', key, g.c('I', v)))
                    a = s.run(m, t, f.copy(), j, depth + 1); o = Frame(); s.merge(c, a, r, o); r = o
                f.loc, f.stk, f.ret, f.fell, f.heap = r.loc, r.stk, r.ret, r.fell, r.heap; pc = j
        return f
    def enter(s, m, args, rt, f):
        ret, fell, f.heap = s.call(m, args, f.heap); f.fell = s.g.op('or', 'I', f.fell, fell)
        if ret is None and rt != 'V': return s.g.c(T(rt), 0) if rt in PRIM else NULL
        return ret
    def invoke(s, cn, mn, md, args, rt, f):
        g = s.g; k = (cn, mn, md)
        if k in SAME: return g.op('copy', SAME[k], args[0])
        if cn in ('java/lang/Math', 'java/lang/StrictMath'):
            if mn == 'sqrt': return g.op('sqrtd', 'D', args[0])
            if mn == 'fma': return g.op('fmaf' if md[1] == 'F' else 'fmad', md[1], *args)
            if mn in CURVES: raise No('curves')
        m = s.w.method(cn, mn, md)
        if not m.flags & 8: raise No('shape')
        return s.enter(m, args, rt, f)
    def block(s, m, pc, f):
        ins, blocks = m.cfg[0], m.cfg[1]; g = s.g; cp = m.cls.cp; S = f.stk; L = f.loc; nxt = pc; ty = s.ty
        if ins[blocks[pc][-1]][0] == 0xbf: f.fell = g.c('I', 1); return 'end', None
        for p in blocks[pc]:
            op, a, nxt = ins[p]
            if op == 0: continue
            if op == 1: S.append(NULL)
            elif 2 <= op <= 8: S.append(g.c('I', op - 3))
            elif op in (9, 10): S.append(g.c('J', op - 9))
            elif 11 <= op <= 13: S.append(g.c('F', (0, 0x3f800000, 0x40000000)[op - 11]))
            elif op in (14, 15): S.append(g.c('D', (0, 0x3ff0000000000000)[op - 14]))
            elif op == 0x10: S.append(g.c('I', a - 256 if a > 127 else a))
            elif op == 0x11: S.append(g.c('I', a - 65536 if a > 32767 else a))
            elif op in (0x12, 0x13, 0x14):
                k = cp[a]
                if isinstance(k, tuple) and k[0] in (3, 4, 5, 6): S.append(g.c('IFJD'[k[0] - 3], k[1]))
                elif isinstance(k, tuple) and k[0] == 8: S.append(s.fresh('java/lang/String', None, True))
                else: raise No('held things')
            elif 0x15 <= op <= 0x2d:
                i = a if op <= 0x19 else (op - 0x1a) % 4
                if L[i] is None: raise No('shape')
                S.append(L[i])
            elif 0x2e <= op <= 0x35 or 0x4f <= op <= 0x56 or op in (0xbc, 0xbd, 0xbe, 0xc5): raise No('rows')
            elif 0x36 <= op <= 0x4e: L[a if op <= 0x3a else (op - 0x3b) % 4] = S.pop()
            elif op == 0x57: S.pop()
            elif op == 0x58:
                if ty(S.pop()) not in 'JD': S.pop()
            elif op == 0x59: S.append(S[-1])
            elif op == 0x5a: v1 = S.pop(); v2 = S.pop(); S += [v1, v2, v1]
            elif op == 0x5b:
                v1 = S.pop(); v2 = S.pop()
                if ty(v2) in 'JD': S += [v1, v2, v1]
                else: v3 = S.pop(); S += [v1, v3, v2, v1]
            elif op == 0x5c:
                if ty(S[-1]) in 'JD': S.append(S[-1])
                else: S += S[-2:]
            elif op == 0x5d:
                v1 = S.pop(); v2 = S.pop()
                if ty(v1) in 'JD': S += [v1, v2, v1]
                else: v3 = S.pop(); S += [v2, v1, v3, v2, v1]
            elif op == 0x5e: raise No('shape')
            elif op == 0x5f: S[-1], S[-2] = S[-2], S[-1]
            elif 0x60 <= op <= 0x73:
                b = S.pop(); x = S.pop(); k = (op - 0x60) // 4; t = 'IJFD'[(op - 0x60) % 4]
                if k >= 3 and t in 'IJ': f.fell = g.op('or', 'I', f.fell, g.op('eq', 'I', b, g.c(t, 0)))
                S.append(g.op('ilfd'[(op - 0x60) % 4] + ('add', 'sub', 'mul', 'div', 'rem')[k], t, x, b))
            elif 0x74 <= op <= 0x77: S.append(g.op('ilfd'[op - 0x74] + 'neg', 'IJFD'[op - 0x74], S.pop()))
            elif 0x78 <= op <= 0x7d: b = S.pop(); x = S.pop(); S.append(g.op('il'[(op - 0x78) % 2] + ('shl', 'shr', 'ushr')[(op - 0x78) // 2], 'IJ'[(op - 0x78) % 2], x, b))
            elif 0x7e <= op <= 0x83: b = S.pop(); x = S.pop(); S.append(g.op(('and', 'or', 'xor')[(op - 0x7e) // 2], 'IJ'[(op - 0x7e) % 2], x, b))
            elif op == 0x84:
                if L[a[0]] is None: raise No('shape')
                L[a[0]] = g.op('iadd', 'I', L[a[0]], g.c('I', a[1]))
            elif 0x85 <= op <= 0x93: S.append(g.op(CONV[op][0], CONV[op][1], S.pop()))
            elif 0x94 <= op <= 0x98: b = S.pop(); x = S.pop(); S.append(g.op(('lcmp', 'fcmpl', 'fcmpg', 'dcmpl', 'dcmpg')[op - 0x94], 'I', x, b))
            elif 0x99 <= op <= 0x9e: return 'if', (g.op(CMP[op - 0x99], 'I', S.pop(), g.c('I', 0)), a, nxt)
            elif 0x9f <= op <= 0xa4: b = S.pop(); x = S.pop(); return 'if', (g.op(CMP[op - 0x9f], 'I', x, b), a, nxt)
            elif op in (0xa5, 0xa6): b = S.pop(); x = S.pop(); return 'if', (g.c('I', int((x.id == b.id) == (op == 0xa5))), a, nxt)
            elif op in (0xc6, 0xc7): o = S.pop(); return 'if', (g.c('I', int((o is NULL) == (op == 0xc6))), a, nxt)
            elif op in (0xa7, 0xc8): return 'go', a
            elif op in (0xaa, 0xab): return 'sw', (S.pop(), a)
            elif 0xac <= op <= 0xb0: f.ret = S.pop() if op != 0xac else s.narrow(S.pop(), m.desc[-1]); return 'end', None
            elif op == 0xb1: return 'end', None
            elif 0xb2 <= op <= 0xb5:
                _, ci, nt = cp[a]; cn = cp[cp[ci][1]]; fn = cp[cp[nt][1]]; fd = cp[cp[nt][2]]; c, (fl, const) = s.w.field(cn, fn, fd); key = (c.name, fn, fd)
                v = S.pop() if op in (0xb3, 0xb5) else None; id = 0
                if op >= 0xb4:
                    o = S.pop()
                    if not isinstance(o, Ref): raise No('shape')
                    if o is NULL: raise No('null')
                    if o.opaque: raise No('strings')
                    id = o.id
                if op in (0xb2, 0xb4):
                    if op == 0xb2 and fn == '$assertionsDisabled': S.append(g.c('I', 1))
                    elif op == 0xb2 and const is not None and fl & 0x18 == 0x18 and fd in PRIM: S.append(g.c(T(fd), const[1]))
                    else: S.append(s.read(f, id, key))
                else:
                    f.heap.setdefault(id, {})[key] = s.narrow(v, fd) if fd in 'ZBCS' else v
                    if id == 0 or s.objs[id].k is not None: s.wrote[(id, key)] = 1
            elif 0xb6 <= op <= 0xb9:
                _, ci, nt = cp[a]; cn = cp[cp[ci][1]]; mn = cp[cp[nt][1]]; md = cp[cp[nt][2]]; ps, rt = sig(md); args = [S.pop() for _ in ps][::-1]
                if op == 0xb8: r = s.invoke(cn, mn, md, args, rt, f)
                else:
                    o = S.pop()
                    if not isinstance(o, Ref): raise No('shape')
                    if o is NULL: raise No('null')
                    if cn[0] == '[': raise No('rows')
                    if mn == '<init>' and cn == 'java/lang/Object': continue
                    r = s.enter(s.w.method(cn, mn, md) if op == 0xb7 else s.virtual(o.cls, mn, md), [o] + args, rt, f)
                if rt != 'V': S.append(r)
            elif op == 0xbb: cn = cp[cp[a][1]]; s.w.get(cn); S.append(s.fresh(cn))
            elif op == 0xc0:
                o = S[-1]
                if not isinstance(o, Ref): raise No('shape')
                if o is not NULL and not s.sub(o.cls, cp[cp[a][1]]): raise No('cast')
            elif op == 0xc1: o = S.pop(); S.append(g.c('I', int(o is not NULL and s.sub(o.cls, cp[cp[a][1]]))))
            elif op in (0xc2, 0xc3): S.pop()
            elif op == 0xba: raise No('closures')
            else: raise No('shape')
        return 'go', nxt
    def outs(s, ret, rt, heap):
        """what a method hands on: what it hands back, and every place it wrote in a thing it was handed"""
        f = Frame(); f.heap = heap; nodes = []; spec = []
        def fields(o, hops, depth):
            cn = o.cls
            while cn:
                c = s.w.get(cn)
                for (fn, fd), (fl, _) in sorted(c.fields.items()):
                    if fl & 8: continue
                    key = (cn, fn, fd)
                    if fd in PRIM: nodes.append(s.read(f, o.id, key)); spec.append(('rf', hops, cn, fn, fd))
                    elif depth < 2 and fd[0] == 'L':
                        v = s.read(f, o.id, key)
                        if v is not NULL and v.k is None and not v.opaque: fields(v, hops + [key], depth + 1)
                cn = c.sup
        if rt in PRIM:
            if ret is None or isinstance(ret, Ref): raise No('shape')
            nodes.append(ret); spec.append(('r', rt))
        elif rt != 'V':
            if not isinstance(ret, Ref): raise No('shape')
            if ret is NULL: spec.append(('rn',))
            elif ret.k is not None: spec.append(('ri', ret.k))
            elif ret.opaque: raise No('strings')
            else: spec.append(('rc', ret.cls)); fields(ret, [], 0)
        for id, key in sorted(s.wrote, key=str):
            if key[2] in PRIM: nodes.append(s.read(f, id, key)); spec.append(('s',) + key if id == 0 else ('f', s.objs[id].k) + key)
        if len(nodes) > 60: raise No('long')
        return nodes, spec

def lit(v): return str(v) if v >= 0 else '((-9223372036854775807) - 1)' if v == -(1 << 63) else f'(-{-v})'
def emit(g, outs):
    """the numbers the answers need, each given a wire, and the braids that bring them there"""
    need = set(); todo = list(outs)
    while todo:
        n = todo.pop()
        if n in need: continue
        need.add(n)
        if g.n[n][0] not in ('c', 'in'): todo += g.n[n][2]
    wire = {}; st = []
    def src(n):
        op, ty, a = g.n[n]
        return lit(a[0]) if op == 'c' else f'a[{a[0]}]' if op == 'in' else f't[{wire[n]}]'
    for n in sorted(need):
        op, ty, a = g.n[n]
        if op in ('c', 'in'): continue
        wire[n] = len(wire); st.append(f't[{wire[n]}] ^= ' + E[op].format(*[src(x) for x in a]))
    return st, len(wire), [src(n) for n in outs]

def written(W, m, label):
    I = Interp(W); ps, rt = sig(m.desc); args = []
    if rt[0] == '[': raise No('rows')
    if not m.flags & 8: args.append(I.thing(('this',), I.lay(m.cls.name, m)))
    for j, p in enumerate(ps): args.append(I.arg(T(p), ('arg', j, p)) if p in PRIM else I.thing(('arg', j), I.lay(p[1:-1] if p[0] == 'L' else p)))
    ret, fell, heap = I.call(m, args, {}); nodes, spec = I.outs(ret, rt, heap); st, nw, srcs = emit(I.g, [fell] + nodes)
    if len(st) > 3000: raise No('long')
    plain = bool(m.flags & 8) and not I.things and [q[0] for q in spec] == ['r']
    return {'key': (m.cls.name, m.name, m.desc), 'static': bool(m.flags & 8), 'size': m.size, 'of': label, 'kind': 'numbers' if plain else 'things', 'ins': I.ins, 'things': I.things, 'spec': spec,
            'st': st, 'nw': nw, 'srcs': srcs}

_W = None
def wake(subs):
    global _W
    _W = World(); _W.subs = subs; _W.add(game / 'client.jar', set())
    for j in sorted((game / 'libraries').rglob('*.jar')): _W.add(j, set())
    _W.add(JDK / 'jmods/java.base.jmod', set(), 'classes/')
def attempt(job):
    label, cn, mn, md = job
    try: m = _W.get(cn).methods[(mn, md)]; m.size = scan(m.code)[0]; return written(_W, m, label)
    except No as e: return str(e)
    except (KeyError, IndexError, TypeError, ValueError, AttributeError, RecursionError) as e: return f'odd {type(e).__name__}: {str(e)[:60]}'

DRIVER = r'''#include "%(name)s.inc"
#include <stdio.h>
static engine W;
static const int NA[] = {%(na)s}, NO[] = {%(no)s};
int main(void) {
    int j, left = 0, lines = 0; long long v;
    while (scanf("%%d", &j) == 1) {
        for (int k = 0; k < NA[j]; k++) { if (scanf("%%lld", &v) != 1) return 2; W.a[k] = v; }
        switch (j) { %(go)s }
        printf("%%d", j); for (int k = 0; k < NO[j]; k++) printf(" %%lld", (long long)W.out[k]); printf("\n");
        switch (j) { %(back)s }
        for (int k = 0; k < NO[j]; k++) left += W.out[k] != 0;
        lines++;
    }
    printf("%%d handed, %%d left behind\n", lines, left);
    return left != 0;
}
'''
def lay(k, items):
    na = max([1] + [len(x['ins']) for x in items]); no = max(len(x['srcs']) for x in items)
    L = ['import glean.speak', 'open glean', 'set_option maxRecDepth 8192', '',
         f'/-! {len(items)} methods of the engine as braids: {sum(len(x["st"]) for x in items)} instructions. each is handed its numbers in a, hands on whether it fell and then its answers, and is undone -/', '',
         'world engine closed where', '  registers', f'    a[k < {na}] : i64', f'    out[k < {no}] : i64', '    t[k] : i64 lent', '  fns'] + ['    ' + x for x in FNS] + ['']
    for j, x in enumerate(items):
        st = x['st']; parts = [st[i:i + 40] for i in range(0, len(st), 40)]; reads = '  '.join(f'out[{i}] ^= {q}' for i, q in enumerate(x['srcs']))
        for i, p in enumerate(parts): L.append(f'part m{j}p{i} of engine {{ ' + '  '.join(p) + ' }')
        if st:
            L.append(f'part m{j}b of engine {{ ' + '  '.join(f'do m{j}p{i}' for i in range(len(parts))) + ' }')
            L.append(f'law m{j}() of engine {{ borrow t[{x["nw"]}] {{ do m{j}b  {reads}  undo m{j}b }} }}')
        else: L.append(f'law m{j}() of engine {{ {reads} }}')
    L.append('def main : IO Unit := speak "" engine [' + ', '.join(f'm{j}.c' for j in range(len(items))) + ']')
    (work / f'b{k}.lean').write_text('\n'.join(L) + '\n')
    (work / f'b{k}.c').write_text(DRIVER % {'name': f'b{k}', 'na': ', '.join(str(len(x['ins'])) for x in items), 'no': ', '.join(str(len(x['srcs'])) for x in items),
                                             'go': ' '.join(f'case {j}: m{j}(&W); break;' for j in range(len(items))), 'back': ' '.join(f'case {j}: m{j}_back(&W); break;' for j in range(len(items)))})

def build(k):
    law = work / f'b{k}.lean'
    p = sp.run([GLEAN, '--law', law], capture_output=True, text=True)
    if p.returncode: return k, 'glean: ' + (p.stdout + p.stderr).strip().split('\n')[0][:240]
    (work / f'b{k}.inc').write_text(p.stdout)
    seal = json.loads(sp.run([GLEAN, '--seal', law], capture_output=True, text=True).stdout or '{}')
    if not (seal.get('closed') and seal.get('foreign') == []): return k, 'seal: the world is not closed'
    for exe, flags in ((f'b{k}.run', ['-O2']), (f'b{k}.true', ['-O1', '-DGLEAN_TRUE'])):
        c = sp.run([CC, *flags, '-w', '-I', work, work / f'b{k}.c', '-o', work / exe, '-lm'], capture_output=True, text=True)
        if c.returncode: return k, 'c: ' + c.stderr.strip().split('\n')[0][:240]
    return k, None

FB = lambda x: struct.unpack('<i', struct.pack('<f', x))[0]
DB = lambda x: struct.unpack('<q', struct.pack('<d', x))[0]
EDGE = {'I': [0, 1, -1, 2, -2, 7, 31, 32, 33, 255, 256, 65535, -65536, 1000003, 0x7fffffff, -0x80000000],
        'J': [0, 1, -1, 2, 63, 64, 0x7fffffff, 0x80000000, -0x80000001, (1 << 63) - 1, -(1 << 63), 1 << 32, 0x5DEECE66D, -1234567890123],
        'F': [FB(x) for x in (0.0, -0.0, 1.0, -1.0, 0.5, 2.0, 0.1, -0.1, 1e-3, 100.0, 16777216.0, 3.4028234e38, 1e-45, float('inf'), float('-inf'), float('nan'), 1.5, -2.5, 360.0, 90.0, 0.99999994)],
        'D': [DB(x) for x in (0.0, -0.0, 1.0, -1.0, 0.5, 2.0, 0.1, -0.1, 1e-9, 1e6, 9007199254740992.0, 1.7976931348623157e308, 5e-324, float('inf'), float('-inf'), float('nan'), 1.5, -2.5, 360.0, 0.49999999999999994)]}
def hand(rng, p, i, j):
    """a number of the kind asked for: the ends and the odd ones first, then as they come"""
    if p == 'Z': return rng.randint(0, 1)
    if p == 'B': return rng.randint(-128, 127)
    if p == 'C': return rng.randint(0, 65535)
    if p == 'S': return rng.randint(-32768, 32767)
    e = EDGE[p]
    if i < 12: return e[(i * 7 + j * 3) % len(e)]
    r = rng.random()
    if p == 'I': return rng.randint(-64, 64) if r < .4 else rng.randint(-100000, 100000) if r < .7 else W32(rng.getrandbits(32))
    if p == 'J': return rng.randint(-64, 64) if r < .4 else rng.randint(-10 ** 10, 10 ** 10) if r < .7 else W64(rng.getrandbits(64))
    x = rng.uniform(-50, 50) if r < .5 else float(rng.randint(-300, 300)) if r < .65 else rng.uniform(-1e6, 1e6) if r < .8 else None
    if p == 'F': return FB(x) if x is not None else W32(rng.getrandbits(32))
    return DB(x) if x is not None else W64(rng.getrandbits(64))
def one(x, rt):
    """what is no number has one pattern"""
    if rt == 'F' and x & 0x7f800000 == 0x7f800000 and x & 0x7fffff: return 0x7fc00000
    if rt == 'D' and x & 0x7ff0000000000000 == 0x7ff0000000000000 and x & 0xfffffffffffff: return 0x7ff8000000000000
    return x
DOT = lambda n: n.replace('/', '.')
def asks(i, x):
    """one method as the java machine is asked it: the things to lay, where each number goes, and what to read afterwards"""
    cn, mn, md = x['key']; L = [f"M {i} {DOT(cn)} {mn} {md} {'S' if x['static'] else 'I'} {len(x['things'])} {len(x['ins'])} {len(x['spec'])}"]
    for how, cls in x['things']: L.append(f'C {DOT(cls)} ' + ('this' if how[0] == 'this' else f'arg {how[1]}' if how[0] == 'arg' else f'field {how[1]} {DOT(how[2])} {how[3]} {how[4]}'))
    for q in x['ins']: L.append(f'I a {q[1]} {q[2]}' if q[0] == 'arg' else f'I f {q[1]} {DOT(q[2])} {q[3]} {q[4]}' if q[0] == 'field' else f'I s {DOT(q[1])} {q[2]} {q[3]}')
    for q in x['spec']:
        if q[0] == 'r': L.append(f'O r {q[1]}')
        elif q[0] == 'rn': L.append('O rn')
        elif q[0] == 'ri': L.append(f'O ri {q[1]}')
        elif q[0] == 'rc': L.append(f'O rc {DOT(q[1])}')
        elif q[0] == 'rf': L.append(f'O rf {len(q[1])}' + ''.join(f' {DOT(h[0])} {h[1]} {h[2]}' for h in q[1]) + f' {DOT(q[2])} {q[3]} {q[4]}')
        elif q[0] == 'f': L.append(f'O f {q[1]} {DOT(q[2])} {q[3]} {q[4]}')
        else: L.append(f'O s {DOT(q[1])} {q[2]} {q[3]}')
    return L + ['V' + ''.join(f' {a}' for a in v) for v in x['vec']]

def make():
    import multiprocessing as mp
    t0 = time.perf_counter(); work.mkdir(parents=True, exist_ok=True); W = World(); own = set(); lib = set(); java = set()
    W.add(game / 'client.jar', own)
    for j in sorted((game / 'libraries').rglob('*.jar')): W.add(j, lib)
    W.add(JDK / 'jmods/java.base.jmod', java, 'classes/')
    census = {}; jobs = []; waits = {}; subs = {}
    for label, names in (('game', own), ('libraries', lib)):
        row = {'classes': 0, 'methods': 0, 'with code': 0, 'bytes': 0, 'instructions': 0, 'numbers only': 0, 'uses': {n: 0 for n in FAMS}}
        for name in sorted(names):
            try: c = W.get(name)
            except (No, IndexError, struct.error): continue
            row['classes'] += 1
            for p in c.ifs + ([c.sup] if c.sup else []): subs.setdefault(p, []).append(name)
            for m in c.methods.values():
                row['methods'] += 1
                if m.code is None: continue
                m.size, fam = scan(m.code); row['with code'] += 1; row['bytes'] += len(m.code); row['instructions'] += m.size; row['numbers only'] += not fam & 15
                for i, n in enumerate(FAMS): row['uses'][n] += fam >> i & 1
                if m.name[0] == '<': continue
                why = 'catches' if m.catches else 'rows' if fam & 2 else 'closures' if fam & 4 else None
                if why: waits[why] = waits.get(why, 0) + 1
                else: jobs.append((label, name, m.name, m.desc))
        census[label] = row
    tried = len(jobs) + sum(waits.values())
    if os.environ.get('ENGINE_STEP'): jobs = jobs[::int(os.environ['ENGINE_STEP'])]
    if os.environ.get('ENGINE_ONLY'): jobs = [j for j in jobs if os.environ['ENGINE_ONLY'] in j[1]]
    print(f"read in {time.perf_counter() - t0:.0f} s: {sum(r['classes'] for r in census.values())} classes, {len(jobs)} methods to try", flush=True)
    done = []; odd = {}
    W.cls.clear(); W.zips.clear()                                                        # the pages are read again by those who try them; here only the counts are kept
    with mp.Pool(6, wake, (subs,), 40) as pool:
        for r in pool.imap(attempt, jobs, 256):
            if isinstance(r, dict): done.append(r)
            elif r.startswith('odd '): waits['shape'] = waits.get('shape', 0) + 1; odd[r] = odd.get(r, 0) + 1
            else: waits[r] = waits.get(r, 0) + 1
    for o, n in sorted(odd.items(), key=lambda kv: -kv[1])[:6]: print(f'  {n} {o}', flush=True)
    done.sort(key=lambda x: x['key'])
    if os.environ.get('ENGINE_MAX'): done = done[::max(1, len(done) // int(os.environ['ENGINE_MAX']))]
    batches = [[]]; count = 0
    for x in done:
        if batches[-1] and (count + len(x['st']) > 3600 or len(batches[-1]) >= 128): batches.append([]); count = 0
        x['at'] = (len(batches) - 1, len(batches[-1])); batches[-1].append(x); count += len(x['st'])
    for f in work.glob('b*'): f.unlink()
    for k, items in enumerate(batches): lay(k, items)
    print(f"written in {time.perf_counter() - t0:.0f} s: {len(done)} braids in {len(batches)} worlds, {sum(len(x['st']) for x in done)} instructions", flush=True)
    with cf.ThreadPoolExecutor(4) as ex: built = dict(ex.map(build, range(len(batches))))
    for k, why in list(built.items())[:400]:
        if why and sum(1 for w in list(built.values())[:k] if w) < 5: print(f'  world {k}: {why}', flush=True)
    print(f"read by glean in {time.perf_counter() - t0:.0f} s: {sum(1 for w in built.values() if w is None)} of {len(batches)} worlds closed", flush=True)
    # the java machine is asked the same
    rng = random.Random(20261224); ask = []; names = game / 'client.txt'
    if names.exists():                                                                    # the two steps the game takes to wake itself, by the names its keepers publish
        cls = None; want = {'net.minecraft.SharedConstants': 'tryDetectVersion', 'net.minecraft.server.Bootstrap': 'bootStrap'}; found = {}
        for line in names.read_text().split('\n'):
            if line and line[0] != ' ' and line[0] != '#': cls = line.split(' -> '); cls = (cls[0], cls[1].rstrip(':'))
            elif cls and cls[0] in want and line.strip().endswith(' ' + want[cls[0]] + '() -> ' + line.split(' -> ')[-1]) and 'void ' in line: found[cls[0]] = (cls[1], line.split(' -> ')[-1])
        ask += [f'W {found[k][0]} {found[k][1]} {k.split(".")[-1]}' for k in want if k in found]
    for i, x in enumerate(done):
        x['i'] = i; kinds = [q[2] if q[0] == 'arg' else q[4] for q in x['ins'] if q[0] != 'static']
        x['vec'] = [[hand(rng, p, v, j) for j, p in enumerate(kinds)] for v in range(K)]; ask += asks(i, x)
    (work / 'ask.txt').write_text('\n'.join(ask) + '\n'); (work / 'cp.txt').write_text('\n'.join(str(p) for p in [game / 'client.jar'] + sorted((game / 'libraries').rglob('*.jar'))) + '\n')
    X = ['--add-exports', 'java.base/jdk.internal.misc=ALL-UNNAMED']
    sp.run([JDK / 'bin/javac', '-nowarn', *X, '-d', work, root / 'tools/Ask.java'], check=True, capture_output=True)
    said = {}; start = 0
    while start < len(done):                                                              # a method that stops the java machine itself is stepped over, and the machine is asked again from the next
        (work / 'said.txt').write_text('')
        try: sp.run([JDK / 'bin/java', '-cp', work, '-Xmx4g', '-Xss8m', '-Djava.awt.headless=true', *X, 'Ask', work / 'cp.txt', work / 'ask.txt', work / 'said.txt', str(start)],
                    stdout=sp.DEVNULL, stderr=sp.DEVNULL, timeout=900, cwd=work)
        except sp.TimeoutExpired: print('  the java machine was stopped after 900 s', flush=True)
        last = start - 1
        for line in (work / 'said.txt').read_text().split('\n'):
            p = line.split(' ')
            if p[0] == 'E': said[int(p[1])] = p[2]; last = max(last, int(p[1]))
            elif p[0] == 'W' and not start: print('  ' + ' '.join(p[1:]), flush=True)
            elif p[0] in ('R', 'X'): said.setdefault(int(p[1]), []).append((p[0] == 'R', p[2:])); last = max(last, int(p[1]))
        if last + 1 < len(done): said[last + 1] = 'StoppedTheMachine'
        start = last + 2
    print(f"asked of the java machine in {time.perf_counter() - t0:.0f} s: {sum(1 for v in said.values() if isinstance(v, list))} of {len(done)} answered", flush=True)
    new = lambda: {'written': 0, 'held': 0, 'numbers': 0, 'agree': 0, 'fell': 0, 'parted': 0}
    tally = {'numbers': new(), 'things': new()}; back = 0; asked = 0; wrong = 0; unwoken = 0; why = {}; parted = []
    for k, items in enumerate(batches):
        if built[k]: continue
        lines = []; rows = []
        for j, x in enumerate(items):
            s = said.get(x['i'])
            if not isinstance(s, list) or len(s) != K: unwoken += 1; w = f"{x['of']}: {s if isinstance(s, str) else 'stopped'}"; why[w] = why.get(w, 0) + 1; continue
            for v, (ok, vals) in zip(x['vec'], s):
                ns = sum(1 for q in x['ins'] if q[0] == 'static'); stat = iter(vals[:ns]); nums = iter(v)
                lines.append(f'{j} ' + ' '.join(str(next(stat) if q[0] == 'static' else next(nums)) for q in x['ins'])); rows.append((x, ok, vals[ns:]))
        if not lines: continue
        text = '\n'.join(lines) + '\n'; r = sp.run([work / f'b{k}.run'], input=text, capture_output=True, text=True); rt = sp.run([work / f'b{k}.true'], input=text, capture_output=True, text=True)
        out = r.stdout.strip().split('\n'); m = re.search(r'(\d+) numbers were asked for and (\d+) of them were wrong', rt.stderr)
        asked += int(m.group(1)) if m else 0; wrong += int(m.group(2)) if m else 1
        fine = {}; came = out[-1].endswith(' 0 left behind') and rt.stdout == r.stdout
        for (x, ok, java), line in zip(rows, out[:-1]):
            o = [int(v) for v in line.split()[1:]]; t = tally[x['kind']]; good = True
            if not ok: t['numbers'] += 1; good = o[0] != 0; t['agree'] += good; t['fell'] += good
            else:
                b = 1
                for q, jv in zip(x['spec'], java):
                    if q[0] in ('rn', 'ri', 'rc'): g1 = jv == '1'
                    else: g1 = jv != 'N' and o[0] == 0 and one(o[b], q[1] if q[0] == 'r' else q[-1]) == int(jv); b += 1
                    t['numbers'] += 1; t['agree'] += g1; good &= g1
                if not x['spec']: t['numbers'] += 1; good = o[0] == 0; t['agree'] += good
            fine[x['i']] = fine.get(x['i'], True) and good
        for i, good in fine.items():
            t = tally[done[i]['kind']]; t['written'] += 1; t['held'] += good; t['parted'] += not good; back += came; done[i]['ok'] = good
            if not good and len(parted) < 8: parted.append(i)
    for i in parted:
        x = done[i]; print(f"  parted: a method of {x['size']} instructions, {len(x['st'])} braids, {len(x['things'])} things, hands on {len(x['spec'])}, world {x['at'][0]} law {x['at'][1]}", flush=True)
    done = [x for x in done if 'ok' in x]
    if unwoken: waits['waking with the whole game'] = unwoken
    face = {'game': json.loads((game / 'fetch.json').read_text()), 'glean': sp.run([GLEAN, '--glean-version'], capture_output=True, text=True).stdout.split()[1], 'machine': platform.machine(),
            'java': sp.run([JDK / 'bin/java', '-version'], capture_output=True, text=True).stderr.split('\n')[0], 'census': census,
            'braids': {'tried': tried, 'written': len(done), 'of the game': sum(x['of'] == 'game' for x in done), 'of its libraries': sum(x['of'] == 'libraries' for x in done),
                       'instructions': sum(len(x['st']) for x in done), 'wires': sum(x['nw'] for x in done), 'largest': max([0] + [len(x['st']) for x in done]),
                       'bytecode': sum(x['size'] for x in done), 'things laid': sum(len(x['things']) for x in done), 'places written': sum(1 for x in done for q in x['spec'] if q[0] in ('f', 's')),
                       'worlds': len(batches), 'closed': sum(1 for w in built.values() if w is None), 'waits': dict(sorted(waits.items(), key=lambda kv: -kv[1]))},
            'held': tally, 'back': back, 'asked': asked, 'wrong': wrong, 'each': K, 'not woken alone': why, 'sample': os.environ.get('ENGINE_STEP') or os.environ.get('ENGINE_MAX') or os.environ.get('ENGINE_ONLY'), 'seconds': round(time.perf_counter() - t0)}
    kept.parent.mkdir(exist_ok=True); kept.write_text(json.dumps(face, indent=1) + '\n')
    for w in ('census', 'read', 'hold', 'things', 'back'): say(w)

def port(target):
    """every world joined into two programs for another machine: one that runs the braids, one that also looks at every number the theorem asks for"""
    zig = os.environ.get('ZIG', str(Path.home() / '.local/share/zig/zig')); out = root / '.build/port' / target; out.mkdir(parents=True, exist_ok=True)
    worlds = sorted(int(q.stem[1:]) for q in work.glob('b*.inc')); exe = '.exe' if 'windows' in target else ''; cpu = ['-mcpu=haswell'] if target.startswith('x86_64') else []
    (out / 'main.c').write_text('#include <stdlib.h>\n' + ''.join(f'int run_{k}(void);\n' for k in worlds) + 'int main(int n, char **a) { switch (n > 1 ? atoi(a[1]) : -1) { '
                                + ' '.join(f'case {k}: return run_{k}();' for k in worlds) + ' } return 2; }\n')
    def one(job):
        k, name, flags = job
        r = sp.run([zig, 'cc', '-target', target, *cpu, *flags, '-w', f'-Dmain=run_{k}', '-I', work, '-c', work / f'b{k}.c', '-o', out / f'b{k}-{name}.o'], capture_output=True, text=True)
        return r.stderr.strip().split('\n')[0][:200] if r.returncode else None
    sizes = []
    for name, flags in (('hold', ['-O2']), ('true', ['-O1', '-DGLEAN_TRUE'])):
        with cf.ThreadPoolExecutor(6) as ex: bad = [b for b in ex.map(one, [(k, name, flags) for k in worlds]) if b]
        if bad: print(f'port: {len(bad)} worlds were not built: {bad[0]}'); return
        r = sp.run([zig, 'cc', '-target', target, *cpu, '-O2', '-w', out / 'main.c', *[out / f'b{k}-{name}.o' for k in worlds], '-o', out / f'frost-{name}{exe}', '-lm'], capture_output=True, text=True)
        if r.returncode: print('port: not joined: ' + r.stderr.strip().split('\n')[0][:200]); return
        for k in worlds: (out / f'b{k}-{name}.o').unlink()
        sizes.append((out / f'frost-{name}{exe}').stat().st_size)
    (out / 'plan.txt').write_text(' '.join(str(len(re.search(r'NA\[\] = \{([^}]*)\}', (work / f'b{k}.c').read_text()).group(1).split(', '))) for k in worlds) + '\n')
    print(f'port: {len(worlds)} worlds joined for {target}: frost-hold{exe} {sizes[0]} bytes, frost-true{exe} {sizes[1]} bytes')

def say(word):
    f = json.loads(kept.read_text()); c = f['census']; b = f['braids']; h = f['held']; g = c['game']; l = c['libraries']; n = g['with code'] + l['with code']; a = h['numbers']; t = h['things']
    if word == 'census':
        print(f"census: the game is {g['classes']} classes, {g['with code']} methods and {g['instructions']} instructions; its libraries are {l['classes']} classes, {l['with code']} methods and {l['instructions']} instructions")
    elif word == 'read':
        print(f"read: {b['written']} of {n} methods of the engine are written as braids, {b['instructions']} instructions on {b['wires']} wires, in {b['closed']} of {b['worlds']} closed worlds read by glean {f['glean']}")
    elif word == 'hold':
        print(f"hold: {a['held']} of {a['written']} hold, {a['agree']} of {a['numbers']} numbers the same as the java machine's to the last bit, {a['parted']} parted")
    elif word == 'things':
        print(f"things: {t['held']} of {t['written']} hold, {t['agree']} of {t['numbers']} numbers the same as the java machine's to the last bit, {t['parted']} parted")
    elif word == 'back':
        print(f"back: {f['back']} of {b['written']} come back to nothing, {f['asked']} wires looked at and {f['wrong']} wrong")
    elif word == 'needs':
        for k, v in b['waits'].items(): print(f'needs: {v} methods wait for {k}')
        for k in FAMS: print(f"uses: {g['uses'][k] + l['uses'][k]} of {n} methods use {k}")
    else: print(f'{word}: not a word yet')

if __name__ == '__main__':
    word = sys.argv[1] if len(sys.argv) > 1 else 'read'
    make() if word == 'make' else port(sys.argv[2]) if word == 'port' else say(word)
