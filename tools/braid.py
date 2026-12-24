#!/usr/bin/env python3
"""braid.py: a program of the game, read once and written as a braid.

    braid.py SOURCE... [--out DIR] [--vectors N] [--name NAME]

a source is glsl as the game hands it to the device. it is read here once. its words are worked through from main: every call
is opened where it stands, every turn of a loop is laid out, both sides of every choice are taken, until nothing is left but
numbers made from numbers. each of those is one instruction: a place takes what other places say, and they are left as they
were. the instructions are written in glean on borrowed wires. the braid is done, what was asked is read, the braid is undone.
numbers are exact, with thirty-two bits after the point.

beside the law it writes what the program is handed and what it hands on, and a set of handed numbers with what a float machine
makes of them, so the braid can be held against the program it was read from. no line of a source is written anywhere."""
import os, re, sys, json, math, hashlib, random
from pathlib import Path

class Err(Exception): pass
ONE = 1 << 32
CAP = 40                                   # the turns laid out for a loop whose end is not known until it runs

# ---------------------------------------------------------------- reading
TOK = re.compile(r'''(?P<ws>\s+|//[^\n]*|/\*.*?\*/)|(?P<num>0[xX][0-9a-fA-F]+[uU]?|(?:\d+\.\d*|\.\d+)(?:[eE][-+]?\d+)?[fF]?|\d+[eE][-+]?\d+[fF]?|\d+[uUfF]?)|(?P<id>[A-Za-z_]\w*)|(?P<op><<=|>>=|\+\+|--|<<|>>|<=|>=|==|!=|&&|\|\||\^\^|\+=|-=|\*=|/=|%=|&=|\|=|\^=|[-+*/%<>=!&|^~?:;,.(){}\[\]])''', re.S)
TYPES = set('void float int uint bool vec2 vec3 vec4 ivec2 ivec3 ivec4 uvec2 uvec3 uvec4 bvec2 bvec3 bvec4 mat2 mat3 mat4 sampler2D samplerCube isamplerBuffer samplerBuffer'.split())
QUALS = set('const in out inout uniform flat smooth noperspective centroid highp mediump lowp precise invariant'.split())
ASSIGN = {'=', '+=', '-=', '*=', '/=', '%=', '&=', '|=', '^=', '<<=', '>>='}
LEVELS = [['||'], ['^^'], ['&&'], ['|'], ['^'], ['&'], ['==', '!='], ['<', '>', '<=', '>='], ['<<', '>>'], ['+', '-'], ['*', '/', '%']]

def pcond(kind, rest, D):
    if kind == 'ifdef': return rest.split()[0] in D
    if kind == 'ifndef': return rest.split()[0] not in D
    e = re.sub(r'defined\s*\(\s*(\w+)\s*\)|defined\s+(\w+)', lambda m: ' True ' if (m.group(1) or m.group(2)) in D else ' False ', rest)
    e = re.sub(r'!(?!=)', ' not ', e.replace('&&', ' and ').replace('||', ' or '))
    e = re.sub(r'\b[A-Za-z_]\w*\b', lambda m: m.group(0) if m.group(0) in ('True', 'False', 'and', 'or', 'not') else str(D.get(m.group(0), '0') or '1'), e)
    try: return bool(eval(e, {'__builtins__': {}}, {}))
    except Exception: raise Err('a condition that is not understood')

def preprocess(text, D):
    text = re.sub(r'/\*.*?\*/', lambda m: '\n' * m.group(0).count('\n'), text, flags=re.S)       # what is only said to the reader
    out = []; stack = []; live = True
    for raw in text.split('\n'):
        line = raw.strip()
        if not line.startswith('#'):
            out.append(raw if live else ''); continue
        m = re.match(r'#\s*(\w+)\s*(.*)', line); d, rest = (m.group(1), re.sub(r'//.*', '', m.group(2)).strip()) if m else ('', '')
        if d in ('ifdef', 'ifndef', 'if'): c = live and pcond(d, rest, D); stack.append([live, c]); live = c
        elif d == 'elif': par, taken = stack[-1]; c = par and not taken and pcond('if', rest, D); stack[-1][1] = taken or c; live = c
        elif d == 'else': par, taken = stack[-1]; live = par and not taken; stack[-1][1] = True
        elif d == 'endif': live = stack.pop()[0]
        elif live and d == 'define':
            m = re.match(r'(\w+)(\([^)]*\))?\s*(.*)', rest)
            if m.group(2): raise Err('a macro that takes arguments')
            D[m.group(1)] = m.group(3)
        elif live and d == 'undef': D.pop(rest, None)
        out.append('')
    return '\n'.join(out)

def lex(text, D, depth=0):
    out = []; pos = 0
    while pos < len(text):
        m = TOK.match(text, pos)
        if not m: raise Err(f'a character that is not understood: {text[pos]!r}')
        pos = m.end(); k = m.lastgroup
        if k == 'ws': continue
        v = m.group(k)
        if k == 'id' and v in D and D[v].strip() and depth < 8: out.extend(lex(D[v], D, depth + 1))
        else: out.append((k, v))
    return out

class Parser:
    def __init__(s, toks): s.t = toks; s.i = 0
    def peek(s, k=0): return s.t[s.i + k][1] if s.i + k < len(s.t) else None
    def kind(s, k=0): return s.t[s.i + k][0] if s.i + k < len(s.t) else None
    def next(s):
        if s.i >= len(s.t): raise Err('the source ends in the middle of something')
        s.i += 1; return s.t[s.i - 1][1]
    def accept(s, v):
        if s.peek() == v: s.i += 1; return True
        return False
    def expect(s, v):
        if not s.accept(v): raise Err(f'{v!r} was looked for and {s.peek()!r} stood there')
    def ident(s):
        if s.kind() != 'id': raise Err(f'a name was looked for and {s.peek()!r} stood there')
        return s.next()
    def arr(s, t):
        while s.accept('['):
            n = None if s.peek() == ']' else s.expr()
            s.expect(']'); t = ('array', t, n)
        return t
    def type(s):
        t = s.next()
        if t not in TYPES: raise Err(f'{t} is no kind of number here')
        return s.arr(t)
    def quals(s):
        q = []
        while True:
            if s.peek() == 'layout':
                s.next(); s.expect('('); depth = 1
                while depth: v = s.next(); depth += (v == '(') - (v == ')')
                q.append('layout')
            elif s.peek() in QUALS: q.append(s.next())
            else: return q
    def unit(s):
        out = []
        while s.peek() is not None:
            if s.accept(';'): continue
            if s.peek() == 'precision':
                while s.next() != ';': pass
                continue
            q = s.quals()
            if s.peek() == 'struct': raise Err('a struct')
            if s.kind() == 'id' and s.peek() not in TYPES and s.peek(1) == '{':
                name = s.next(); s.next(); members = []
                while not s.accept('}'):
                    s.quals(); t = s.type()
                    while True:
                        n = s.ident(); members.append((s.arr(t), n))
                        if not s.accept(','): break
                    s.expect(';')
                inst = s.ident() if s.kind() == 'id' else None
                s.expect(';'); out.append(('block', name, members, inst)); continue
            t = s.type(); name = s.ident()
            if s.accept('('):
                params = []
                if s.peek() == 'void' and s.peek(1) == ')': s.next()
                while not s.accept(')'):
                    pq = s.quals(); pt = s.type(); pn = s.ident() if s.kind() == 'id' else '_'
                    params.append((pq, s.arr(pt), pn)); s.accept(',')
                if s.accept(';'): continue
                out.append(('func', t, name, params, s.block()))
            else:
                while True:
                    ty = s.arr(t); init = s.assign() if s.accept('=') else None
                    out.append(('gvar', q, ty, name, init))
                    if not s.accept(','): break
                    name = s.ident()
                s.expect(';')
        return out
    def block(s):
        s.expect('{'); out = []
        while not s.accept('}'): out.append(s.stmt())
        return ('block', out)
    def isdecl(s):
        v = s.peek()
        if v in QUALS: return True
        if v not in TYPES: return False
        k = 1
        while s.peek(k) == '[':
            while s.peek(k) != ']': k += 1
            k += 1
        return s.kind(k) == 'id'
    def decl(s):
        q = s.quals(); t = s.type(); items = []
        while True:
            name = s.ident(); ty = s.arr(t); init = s.assign() if s.accept('=') else None
            items.append((ty, name, init))
            if not s.accept(','): break
        s.expect(';'); return ('decl', q, items)
    def stmt(s):
        v = s.peek()
        if v == '{': return s.block()
        if v == ';': s.next(); return ('block', [])
        if v == 'if':
            s.next(); s.expect('('); c = s.expr(); s.expect(')'); a = s.stmt(); b = s.stmt() if s.accept('else') else None
            return ('if', c, a, b)
        if v == 'for':
            s.next(); s.expect('(')
            init = s.decl() if s.isdecl() else (None if s.accept(';') else s.exprstmt())
            c = None if s.peek() == ';' else s.expr(); s.expect(';')
            step = None if s.peek() == ')' else s.expr(); s.expect(')')
            return ('for', init, c, step, s.stmt())
        if v == 'while': s.next(); s.expect('('); c = s.expr(); s.expect(')'); return ('for', None, c, None, s.stmt())
        if v == 'return': s.next(); e = None if s.peek() == ';' else s.expr(); s.expect(';'); return ('return', e)
        if v in ('discard', 'break', 'continue'): s.next(); s.expect(';'); return (v,)
        if v in ('do', 'switch'): raise Err(f'a {v}')
        if s.isdecl(): return s.decl()
        return s.exprstmt()
    def exprstmt(s): e = s.expr(); s.expect(';'); return ('expr', e)
    def expr(s):
        e = s.assign()
        while s.accept(','): e = ('seq', e, s.assign())
        return e
    def assign(s):
        a = s.cond()
        if s.peek() in ASSIGN and s.kind() == 'op': op = s.next(); return ('assign', op, a, s.assign())
        return a
    def cond(s):
        c = s.binary(0)
        if s.accept('?'): a = s.expr(); s.expect(':'); return ('cond', c, a, s.assign())
        return c
    def binary(s, lv):
        if lv == len(LEVELS): return s.unary()
        a = s.binary(lv + 1)
        while s.kind() == 'op' and s.peek() in LEVELS[lv]: a = ('bin', s.next(), a, s.binary(lv + 1))
        return a
    def unary(s):
        v = s.peek()
        if s.kind() == 'op' and v in ('-', '+', '!', '~'): s.next(); return ('un', v, s.unary())
        if v in ('++', '--'): s.next(); return ('assign', v[0] + '=', s.unary(), ('num', 1))
        return s.postfix()
    def postfix(s):
        e = s.primary()
        while True:
            if s.accept('['): i = s.expr(); s.expect(']'); e = ('index', e, i)
            elif s.accept('.'):
                f = s.ident()
                if s.accept('('): s.expect(')'); e = ('length', e)
                else: e = ('field', e, f)
            elif s.peek() in ('++', '--'): e = ('post', s.next(), e)
            else: return e
    def args(s):
        a = []
        if s.accept(')'): return a
        if s.peek() == 'void' and s.peek(1) == ')': s.next(); s.next(); return a
        while True:
            a.append(s.assign())
            if s.accept(')'): return a
            s.expect(',')
    def primary(s):
        k, v = s.kind(), s.peek()
        if k == 'num':
            s.next()
            if v[:2] in ('0x', '0X'): return ('num', int(v.rstrip('uU'), 16))
            if any(c in v for c in '.eEfF'): return ('num', float(v.rstrip('fF')))
            return ('num', int(v.rstrip('uU')))
        if v == '(': s.next(); e = s.expr(); s.expect(')'); return e
        if k == 'id':
            s.next()
            if v in ('true', 'false'): return ('num', v == 'true')
            if v in TYPES: t = s.arr(v); s.expect('('); return ('ctor', t, s.args())
            if s.accept('('): return ('call', v, s.args())
            return ('var', v)
        raise Err(f'{v!r} stood where a number was looked for')

# ---------------------------------------------------------------- numbers that are not known until the program runs
class S:
    __slots__ = ('n', 'ty')
    def __init__(s, n, ty): s.n = n; s.ty = ty
class V:
    __slots__ = ('c',)
    def __init__(s, c): s.c = list(c)
class M:
    __slots__ = ('cols',)
    def __init__(s, cols): s.cols = [list(c) for c in cols]
class A:
    __slots__ = ('items',)
    def __init__(s, items): s.items = list(items)
class Smp:
    __slots__ = ('slot', 'kind', 'cube')
    def __init__(s, slot, kind): s.slot = slot; s.kind = kind; s.cube = kind == 'samplerCube'
class Cell:
    __slots__ = ('v',)
    def __init__(s, v): s.v = v
class Frame:
    def __init__(s, returned, retval): s.returned = returned; s.retval = retval; s.loops = []

def isnum(x): return isinstance(x, (int, float, S))
def sty(x): return x.ty if isinstance(x, S) else 'b' if isinstance(x, bool) else 'i' if isinstance(x, int) else 'f'
def tinfo(t):
    if t in ('float',): return 'f', 1, 0
    if t in ('int', 'uint'): return 'i', 1, 0
    if t == 'bool': return 'b', 1, 0
    if t.startswith('mat'): return 'f', int(t[3]) ** 2, int(t[3])
    return {'v': 'f', 'i': 'i', 'u': 'i', 'b': 'b'}[t[0]], int(t[-1]), 0
def trunc(a): return int(a)
FOLD = {
    'add': lambda a, b: a + b, 'sub': lambda a, b: a - b, 'mul': lambda a, b: a * b, 'div': lambda a, b: a / b if b else 0.0,
    'min': min, 'max': max, 'lt': lambda a, b: a < b, 'le': lambda a, b: a <= b, 'eq': lambda a, b: a == b, 'ne': lambda a, b: a != b,
    'iadd': lambda a, b: a + b, 'isub': lambda a, b: a - b, 'imul': lambda a, b: a * b, 'idiv': lambda a, b: trunc(a / b) if b else 0,
    'imod': lambda a, b: int(math.fmod(a, b)) if b else 0, 'ishl': lambda a, b: a << b, 'ishr': lambda a, b: a >> b,
    'iand': lambda a, b: a & b, 'ior': lambda a, b: a | b, 'ixor': lambda a, b: a ^ b,
    'ilt': lambda a, b: a < b, 'ile': lambda a, b: a <= b, 'ieq': lambda a, b: a == b, 'ine': lambda a, b: a != b,
    'and': lambda a, b: a and b, 'or': lambda a, b: a or b,
    'neg': lambda a: -a, 'abs': abs, 'floor': lambda a: float(math.floor(a)), 'fract': lambda a: a - math.floor(a), 'sqrt': lambda a: math.sqrt(a) if a > 0 else 0.0,
    'log2': lambda a: math.log2(a) if a > 0 else -64.0, 'not': lambda a: not a, 'ineg': lambda a: -a, 'itof': float, 'ftoi': trunc,
    'sel': lambda c, a, b: a if c else b, 'hyp': math.hypot, 'rootmul': lambda a, b: math.sqrt(a * b) if a * b > 0 else 0.0,
}
RES = {'lt': 'b', 'le': 'b', 'eq': 'b', 'ne': 'b', 'ilt': 'b', 'ile': 'b', 'ieq': 'b', 'ine': 'b', 'and': 'b', 'or': 'b', 'not': 'b', 'itof': 'f', 'ftoi': 'i'}

class Graph:
    def __init__(g): g.nodes = []; g.memo = {}
    @staticmethod
    def key(x):
        if isinstance(x, S): return x.n
        if isinstance(x, tuple): return x
        if isinstance(x, bool): return ('b', x)
        if isinstance(x, int): return ('i', x)
        return ('f', float(x).hex())
    def mk(g, op, ty, *a):
        k = (op, ty) + tuple(g.key(x) for x in a)
        r = g.memo.get(k)
        if r is None: g.nodes.append((op, ty, a)); r = g.memo[k] = S(len(g.nodes) - 1, ty)
        return r
    def op(g, name, *a):
        if not any(isinstance(x, S) for x in a): return FOLD[name](*a)
        ty = RES.get(name) or ('i' if name[0] == 'i' else 'f')
        if name in ('add', 'iadd', 'ior', 'ixor') and (a[0] is not True and a[0] is not False):
            if not isinstance(a[0], S) and a[0] == 0: return a[1]
            if not isinstance(a[1], S) and a[1] == 0: return a[0]
        if name in ('sub', 'isub', 'ishl', 'ishr') and not isinstance(a[1], S) and a[1] == 0: return a[0]
        if name in ('mul', 'imul'):
            for x, y in ((a[0], a[1]), (a[1], a[0])):
                if not isinstance(x, S) and x == 1: return y
                if not isinstance(x, S) and x == 0: return x
        if name == 'div' and not isinstance(a[1], S) and a[1] == 1: return a[0]
        if name == 'and':
            for x, y in ((a[0], a[1]), (a[1], a[0])):
                if x is True: return y
                if x is False: return False
        if name == 'or':
            for x, y in ((a[0], a[1]), (a[1], a[0])):
                if x is False: return y
                if x is True: return True
        if name == 'sel':
            if g.key(a[1]) == g.key(a[2]): return a[1]
            ty = sty(a[1])
        if name == 'sqrt' and isinstance(a[0], S):                 # a root of squares or of a product is taken on twice the width: small numbers lose nothing
            op, _, b = g.nodes[a[0].n]
            sq = lambda x: isinstance(x, S) and g.nodes[x.n][0] == 'mul' and g.key(g.nodes[x.n][2][0]) == g.key(g.nodes[x.n][2][1])
            if op == 'add' and sq(b[0]) and sq(b[1]): return g.mk('hyp', 'f', g.nodes[b[0].n][2][0], g.nodes[b[1].n][2][0])
            if op == 'add' and sq(b[1]) and isinstance(b[0], S) and g.nodes[b[0].n][0] == 'add' and all(sq(x) for x in g.nodes[b[0].n][2]):
                x, y = [g.nodes[q.n][2][0] for q in g.nodes[b[0].n][2]]; return g.mk('hyp', 'f', g.mk('hyp', 'f', x, y), g.nodes[b[1].n][2][0])
            if op == 'mul' and sq(a[0]): return g.op('abs', b[0])
            if op == 'mul': return g.mk('rootmul', 'f', b[0], b[1])
        return g.mk(name, ty, *a)

SWZ = {c: i for names in ('xyzw', 'rgba', 'stpq') for i, c in enumerate(names)}
STD = {'float': (4, 4), 'int': (4, 4), 'uint': (4, 4), 'bool': (4, 4), 'vec2': (8, 8), 'ivec2': (8, 8), 'vec3': (16, 12), 'ivec3': (16, 12), 'vec4': (16, 16), 'ivec4': (16, 16), 'mat2': (16, 32), 'mat3': (16, 48), 'mat4': (16, 64)}

class Interp:
    def __init__(s, unit, stage):
        s.g = Graph(); s.stage = stage; s.funcs = {}; s.cells = []; s.scopes = [{}]; s.frames = []
        s.a = []; s.u = []; s.blocks = []; s.samplers = []; s.outs = []; s.notes = []; s.next = False; s.shifted = {}
        s.discard = s.cell(False)
        for d in unit:
            if d[0] == 'func': s.funcs.setdefault(d[2], []).append(d)
        if stage == 'vertex':
            s.scopes[0]['gl_Position'] = s.cell(V([0.0] * 4)); s.scopes[0]['gl_PointSize'] = s.cell(1.0)
            s.outs.append(('gl_Position', 'vec4', False))
        for d in unit:
            if d[0] == 'block': s.block(d)
            elif d[0] == 'gvar': s.gvar(d)
        if stage == 'vertex': s.scopes[0]['gl_VertexID'] = s.handed('gl_VertexID', 'int', True)
        else:
            s.scopes[0]['gl_FragCoord'] = s.handed('gl_FragCoord', 'vec4', False)
            s.scopes[0]['gl_FrontFacing'] = s.handed('gl_FrontFacing', 'bool', True)
        if 'main' not in s.funcs: raise Err('no main')
        s.call_fn(s.funcs['main'][0], [])
    # ---- what it is handed
    def cell(s, v): c = Cell(v); s.cells.append(c); return c
    def shaped(s, t, scalars):
        if isinstance(t, tuple):
            n = s.count(t); per = s.width(t[1]); return A([s.shaped(t[1], scalars[i * per:(i + 1) * per]) for i in range(n)])
        base, n, m = tinfo(t)
        if m: return M([scalars[c * m:(c + 1) * m] for c in range(m)])
        return scalars[0] if n == 1 else V(scalars)
    def count(s, t):
        n = s.ev(t[2]) if t[2] is not None else None
        if not isinstance(n, int): raise Err('a row whose length is not a plain number')
        return n
    def width(s, t): return s.count(t) * s.width(t[1]) if isinstance(t, tuple) else tinfo(t)[1]
    def handed(s, name, t, flat):
        base, n, _ = tinfo(t); first = len(s.a)
        for i in range(n): s.a.append((name, i, base, flat))
        return s.cell(s.shaped(t, [s.g.mk('in', base, ('a', first + i)) for i in range(n)]))
    def uniform(s, name, t, block, offset):
        if isinstance(t, tuple):
            n = s.count(t); al, size = STD[t[1]]; stride = (size + 15) // 16 * 16
            return A([s.uniform(name, t[1], block, offset + i * stride) for i in range(n)])
        base, n, m = tinfo(t); first = len(s.u)
        for i in range(n): s.u.append((name, i, base, block, offset + ((i // m) * 16 + (i % m) * 4 if m else i * 4)))
        return s.shaped(t, [s.g.mk('in', base, ('u', first + i)) for i in range(n)])
    def block(s, d):
        _, name, members, inst = d; off = 0; ns = {}; laid = []
        for t, n in members:
            al, size = STD[t] if not isinstance(t, tuple) else (16, (STD[t[1]][1] + 15) // 16 * 16 * s.count(t))
            off = (off + al - 1) // al * al
            ns[n] = s.cell(s.uniform(n, t, name, off)); laid.append((n, t if not isinstance(t, tuple) else f'{t[1]}[{s.count(t)}]', off)); off += size
        s.blocks.append((name, laid, (off + 15) // 16 * 16))
        if inst: s.scopes[0][inst] = ns
        else: s.scopes[0].update(ns)
    def gvar(s, d):
        _, q, t, name, init = d
        if 'uniform' in q:
            if t in ('sampler2D', 'samplerCube', 'isamplerBuffer', 'samplerBuffer'): s.samplers.append((name, t)); s.scopes[0][name] = Smp(len(s.samplers) - 1, t)
            else: s.scopes[0][name] = s.cell(s.uniform(name, t, None, 0))
        elif 'in' in q:
            base = tinfo(t if not isinstance(t, tuple) else t[1])[0]
            s.scopes[0][name] = s.handed(name, t, 'flat' in q or base != 'f')
        elif 'out' in q:
            s.scopes[0][name] = s.cell(s.zero(t)); s.outs.append((name, t, 'flat' in q))
        else: s.scopes[0][name] = s.cell(s.conv(s.ev(init), t) if init is not None else s.zero(t))
    def zero(s, t):
        if isinstance(t, tuple): return A([s.zero(t[1]) for _ in range(s.count(t))])
        base, n, m = tinfo(t); z = {'f': 0.0, 'i': 0, 'b': False}[base]
        return s.shaped(t, [z] * n)
    # ---- one number
    def tof(s, x):
        k = sty(x)
        return x if k == 'f' else s.g.op('itof', x) if k == 'i' else s.g.op('sel', x, 1.0, 0.0)
    def toi(s, x):
        k = sty(x)
        return x if k == 'i' else s.g.op('ftoi', x) if k == 'f' else s.g.op('sel', x, 1, 0)
    def tob(s, x):
        k = sty(x)
        return x if k == 'b' else s.g.op('ine', x, 0) if k == 'i' else s.g.op('ne', x, 0.0)
    def to(s, x, base): return s.tof(x) if base == 'f' else s.toi(x) if base == 'i' else s.tob(x)
    def ar(s, op, a, b):
        if sty(a) == 'f' or sty(b) == 'f':
            a, b = s.tof(a), s.tof(b)
            if op == '%': return s.g.op('sub', a, s.g.op('mul', b, s.g.op('floor', s.g.op('div', a, b))))
            return s.g.op({'+': 'add', '-': 'sub', '*': 'mul', '/': 'div'}[op], a, b)
        a, b = s.toi(a), s.toi(b)
        return s.g.op({'+': 'iadd', '-': 'isub', '*': 'imul', '/': 'idiv', '%': 'imod', '<<': 'ishl', '>>': 'ishr', '&': 'iand', '|': 'ior', '^': 'ixor'}[op], a, b)
    def cmp(s, op, a, b):
        if op in ('>', '>='): a, b, op = b, a, {'>': '<', '>=': '<='}[op]
        f = sty(a) == 'f' or sty(b) == 'f'
        if sty(a) == 'b' and sty(b) == 'b': a, b = s.toi(a), s.toi(b)
        a, b = (s.tof(a), s.tof(b)) if f else (s.toi(a), s.toi(b))
        return s.g.op(('' if f else 'i') + {'<': 'lt', '<=': 'le', '==': 'eq', '!=': 'ne'}[op], a, b)
    def sel(s, c, a, b):
        if sty(a) != sty(b):
            base = 'f' if 'f' in (sty(a), sty(b)) else 'i'; a, b = s.to(a, base), s.to(b, base)
        return s.g.op('sel', c, a, b)
    def select(s, c, a, b):
        if a is None: return b
        if b is None: return a
        if isinstance(a, V): return V([s.sel(c, x, y) for x, y in zip(a.c, b.c)])
        if isinstance(a, M): return M([[s.sel(c, x, y) for x, y in zip(p, q)] for p, q in zip(a.cols, b.cols)])
        if isinstance(a, A): return A([s.select(c, x, y) for x, y in zip(a.items, b.items)])
        if isnum(a) and isnum(b): return s.sel(c, a, b)
        if a is b: return a
        raise Err('a choice between two things that are not numbers')
    def conv(s, v, t):
        if v is None: raise Err('nothing where a number was needed')
        if isinstance(t, tuple) or isinstance(v, (M, A, Smp, dict)): return v
        base, n, m = tinfo(t)
        if isinstance(v, V): return V([s.to(x, base) for x in v.c])
        return s.to(v, base)
    # ---- many numbers
    def each(s, f, *xs):
        n = max((len(x.c) for x in xs if isinstance(x, V)), default=0)
        for x in xs:
            if isinstance(x, (M, A, Smp, dict)) or x is None: raise Err('a sum over things that are not numbers')
        if not n: return f(*xs)
        return V([f(*[(x.c[i] if isinstance(x, V) else x) for x in xs]) for i in range(n)])
    def binop(s, op, a, b):
        if isinstance(a, M) or isinstance(b, M):
            if op == '*':
                if isinstance(a, M) and isinstance(b, V): return V([s.dot([col[r] for col in a.cols], b.c) for r in range(len(a.cols))])
                if isinstance(a, V) and isinstance(b, M): return V([s.dot(a.c, col) for col in b.cols])
                if isinstance(a, M) and isinstance(b, M): return M([[s.dot([col[r] for col in a.cols], bc) for r in range(len(a.cols))] for bc in b.cols])
            x, y = (a, b) if isinstance(a, M) else (b, a)
            if isnum(y): return M([[s.ar(op, e, y) if x is a else s.ar(op, y, e) for e in col] for col in x.cols])
            if isinstance(y, M): return M([[s.ar(op, e, f) for e, f in zip(p, q)] for p, q in zip(a.cols, b.cols)])
            raise Err('a sum of a table and something else')
        if op in ('+', '-', '*', '/', '%', '<<', '>>', '&', '|', '^'): return s.each(lambda x, y: s.ar(op, x, y), a, b)
        if op in ('==', '!='):
            if isinstance(a, V):
                r = True
                for x, y in zip(a.c, b.c): r = s.g.op('and', r, s.cmp('==', x, y))
                return r if op == '==' else s.g.op('not', r)
            return s.cmp(op, a, b)
        if op in ('<', '>', '<=', '>='): return s.cmp(op, a, b)
        if op == '&&': return s.g.op('and', s.tob(a), s.tob(b))
        if op == '||': return s.g.op('or', s.tob(a), s.tob(b))
        if op == '^^': return s.cmp('!=', s.tob(a), s.tob(b))
        raise Err(f'{op} is not understood')
    def dot(s, a, b):
        r = 0.0
        for x, y in zip(a, b): r = s.ar('+', r, s.ar('*', x, y))
        return r
    def flat(s, vals):
        out = []
        for v in vals:
            if isinstance(v, V): out += v.c
            elif isinstance(v, M): out += [x for col in v.cols for x in col]
            elif isnum(v): out.append(v)
            else: raise Err('something that is not a number was put into a vector')
        return out
    def ctor(s, t, vals):
        if isinstance(t, tuple): return A([s.conv(v, t[1]) for v in vals])
        base, n, m = tinfo(t)
        if m:
            if len(vals) == 1 and isinstance(vals[0], M):
                src = vals[0].cols
                return M([[src[c][r] if c < len(src) and r < len(src) else (1.0 if c == r else 0.0) for r in range(m)] for c in range(m)])
            f = [s.tof(x) for x in s.flat(vals)]
            if len(f) == 1: return M([[f[0] if c == r else 0.0 for r in range(m)] for c in range(m)])
            if len(f) < m * m: raise Err('too few numbers for a table')
            return M([f[c * m:(c + 1) * m] for c in range(m)])
        f = [s.to(x, base) for x in s.flat(vals)]
        if n == 1: return f[0]
        if len(f) == 1: f = f * n
        if len(f) < n: raise Err('too few numbers for a vector')
        return V(f[:n])
    # ---- names and places
    def find(s, name):
        for sc in reversed(s.scopes):
            if name in sc: return sc[name]
        raise Err(f'{name} is not known')
    def swizzle(s, v, f):
        if not isinstance(v, V):
            if isnum(v) and all(c in 'xrs' for c in f): return v if len(f) == 1 else V([v] * len(f))
            raise Err('a part was asked of something that has none')
        idx = [SWZ[c] for c in f]
        return v.c[idx[0]] if len(idx) == 1 else V([v.c[i] for i in idx])
    def at(s, b, i):
        items = b.c if isinstance(b, V) else [V(c) for c in b.cols] if isinstance(b, M) else b.items if isinstance(b, A) else None
        if items is None: raise Err('a place was asked of something that has none')
        i = s.toi(i) if isnum(i) else i
        if isinstance(i, int):
            if not 0 <= i < len(items): raise Err('a place past the end')
            return items[i]
        r = items[-1]
        for k in range(len(items) - 2, -1, -1): r = s.select(s.g.op('ieq', i, k), items[k], r)
        return r
    def lv(s, e):
        k = e[0]
        if k == 'var':
            c = s.find(e[1])
            if not isinstance(c, Cell): raise Err(f'{e[1]} can not be written to')
            return (lambda: c.v), (lambda v: setattr(c, 'v', v))
        if k == 'field':
            if e[1][0] == 'var' and isinstance(s.find(e[1][1]), dict):
                c = s.find(e[1][1])[e[2]]; return (lambda: c.v), (lambda v: setattr(c, 'v', v))
            get, put = s.lv(e[1]); idx = [SWZ[c] for c in e[2]]
            def write(v):
                b = get(); comps = list(b.c); vs = v.c if isinstance(v, V) else [v]; base = sty(comps[0])
                for i, x in zip(idx, vs): comps[i] = s.to(x, base)
                put(V(comps))
            return (lambda: s.swizzle(get(), e[2])), write
        if k == 'index':
            get, put = s.lv(e[1]); i = s.ev(e[2]); i = s.toi(i)
            def write(v):
                b = get()
                items = list(b.c) if isinstance(b, V) else [V(c) for c in b.cols] if isinstance(b, M) else list(b.items)
                if isinstance(i, int): items[i] = v
                else: items = [s.select(s.g.op('ieq', i, j), v, old) for j, old in enumerate(items)]
                put(V(items) if isinstance(b, V) else M([x.c for x in items]) if isinstance(b, M) else A(items))
            return (lambda: s.at(get(), i)), write
        raise Err('something that is no place was written to')
    # ---- the words of the program
    def ev(s, e):
        k = e[0]
        if k == 'num': return e[1]
        if k == 'var':
            c = s.find(e[1]); return c.v if isinstance(c, Cell) else c
        if k == 'field':
            b = s.ev(e[1])
            if isinstance(b, dict): return b[e[2]].v
            return s.swizzle(b, e[2])
        if k == 'index': return s.at(s.ev(e[1]), s.ev(e[2]))
        if k == 'length':
            b = s.ev(e[1]); return len(b.items) if isinstance(b, A) else len(b.c) if isinstance(b, V) else len(b.cols)
        if k == 'un':
            v = s.ev(e[2])
            if e[1] == '+': return v
            if e[1] == '-':
                if isinstance(v, M): return M([[s.g.op('neg', s.tof(x)) for x in col] for col in v.cols])
                return s.each(lambda x: s.g.op('neg' if sty(x) == 'f' else 'ineg', x if sty(x) != 'b' else s.toi(x)), v)
            if e[1] == '!': return s.each(lambda x: s.g.op('not', s.tob(x)), v)
            return s.each(lambda x: s.g.op('ixor', s.toi(x), -1), v)
        if k == 'bin':
            if e[1] in ('&&', '||'):
                a = s.tob(s.ev(e[2]))
                if a is (e[1] == '||'): return a
            return s.binop(e[1], s.ev(e[2]), s.ev(e[3]))
        if k == 'cond':
            c = s.tob(s.ev(e[1]))
            if c is True: return s.ev(e[2])
            if c is False: return s.ev(e[3])
            r = [None, None]
            s.branch(c, lambda: r.__setitem__(0, s.ev(e[2])), lambda: r.__setitem__(1, s.ev(e[3])))
            return s.select(c, r[0], r[1])
        if k == 'assign':
            get, put = s.lv(e[2]); v = s.ev(e[3])
            if e[1] != '=': v = s.binop(e[1][:-1], get(), v)
            old = get()
            if isinstance(old, V) or isnum(old):
                base = sty(old.c[0] if isinstance(old, V) else old)
                v = V([s.to(x, base) for x in v.c]) if isinstance(v, V) else s.to(v, base) if isnum(v) else v
                if isinstance(old, V) and isnum(v): v = V([v] * len(old.c))
            put(v); return v
        if k == 'post':
            get, put = s.lv(e[2]); old = get(); put(s.binop(e[1][0], old, 1)); return old
        if k == 'seq': s.ev(e[1]); return s.ev(e[2])
        if k == 'ctor': return s.ctor(e[1], [s.ev(a) for a in e[2]])
        if k == 'call':
            if e[1] in s.funcs:
                fns = [f for f in s.funcs[e[1]] if len(f[3]) == len(e[2])]
                if not fns: raise Err(f'{e[1]} is called with a number of things it does not take')
                return s.call_fn(fns[0], e[2])
            return s.builtin(e[1], [s.ev(a) for a in e[2]])
        raise Err(f'{k} is not understood')
    def call_fn(s, fn, args):
        _, rt, name, params, body = fn
        if len(s.frames) > 40: raise Err('a program that calls itself')
        vals = []; back = []
        for (q, pt, pn), a in zip(params, args):
            if 'out' in q or 'inout' in q:
                get, put = s.lv(a); back.append((pn, put)); vals.append(get() if 'inout' in q else s.zero(pt))
            else: vals.append(s.conv(s.ev(a), pt))
        keep = s.scopes; local = {pn: s.cell(v) for (q, pt, pn), v in zip(params, vals)}
        s.scopes = [keep[0], local]; fr = Frame(s.cell(False), s.cell(None)); s.frames.append(fr)
        s.do(body)
        s.frames.pop(); s.scopes = keep
        for pn, put in back: put(local[pn].v)
        return None if rt == 'void' else s.conv(fr.retval.v, rt)
    def guard(s):
        f = s.frames[-1]; x = f.returned.v
        if f.loops: x = s.g.op('or', x, s.g.op('or', f.loops[-1][0].v, f.loops[-1][1].v))
        return s.g.op('not', x)
    def run(s, st):
        g = s.guard()
        if g is True: s.do(st)
        elif g is not False: s.branch(g, lambda: s.do(st), None)
    def branch(s, c, fa, fb):
        snap = [(cl, cl.v) for cl in s.cells]; n = len(s.cells)
        fa(); ta = [cl.v for cl, _ in snap]
        for cl, v in snap: cl.v = v
        del s.cells[n:]
        if fb: fb()
        del s.cells[n:]
        for (cl, _), a in zip(snap, ta):
            if a is not cl.v: cl.v = s.select(c, a, cl.v)
    def do(s, st):
        k = st[0]
        if k == 'block':
            s.scopes.append({})
            for x in st[1]: s.run(x)
            s.scopes.pop()
        elif k == 'decl':
            for t, name, init in st[2]: s.scopes[-1][name] = s.cell(s.conv(s.ev(init), t) if init is not None else s.zero(t))
        elif k == 'expr': s.ev(st[1])
        elif k == 'if':
            c = s.tob(s.ev(st[1]))
            if c is True: s.run(st[2])
            elif c is False:
                if st[3]: s.run(st[3])
            else: s.branch(c, lambda: s.run(st[2]), (lambda: s.run(st[3])) if st[3] else None)
        elif k == 'for': s.loop(st)
        elif k == 'return':
            f = s.frames[-1]
            if st[1] is not None: f.retval.v = s.ev(st[1])
            f.returned.v = True
        elif k == 'discard': s.discard.v = True
        elif k == 'break': s.frames[-1].loops[-1][0].v = True
        elif k == 'continue': s.frames[-1].loops[-1][1].v = True
        else: raise Err(f'{k} is not understood')
    def loop(s, st):
        _, init, cond, step, body = st
        s.scopes.append({})
        if init: s.do(init)
        f = s.frames[-1]; rec = (s.cell(False), s.cell(False)); f.loops.append(rec); turns = 0
        def once():
            rec[1].v = False
            s.run(body)
            rec[1].v = False
            if step is not None:
                g = s.g.op('not', s.g.op('or', rec[0].v, f.returned.v))
                if g is True: s.ev(step)
                elif g is not False: s.branch(g, lambda: s.ev(step), None)
        while True:
            c = True if cond is None else s.tob(s.ev(cond))
            c = s.g.op('and', c, s.g.op('not', s.g.op('or', rec[0].v, f.returned.v)))
            if c is False: break
            if turns >= (CAP if c is not True else 4096):
                s.notes.append(f'a loop was cut at {turns} turns'); break
            if c is True: once()
            else: s.branch(c, once, None)
            turns += 1
        f.loops.pop(); s.scopes.pop()
    # ---- the words it does not write itself
    def need(s, x):
        if isinstance(x, (M, A, Smp, dict)) or x is None: raise Err('a number was needed')
        return x
    def f1(s, op): return lambda x: s.g.op(op, s.tof(x))
    def builtin(s, name, a):
        g = s.g; E = s.each
        def F(op): return lambda *xs: g.op(op, *[s.tof(x) for x in xs])
        def mn(x, y): return g.op('imin', x, y) if False else (g.op('min', s.tof(x), s.tof(y)) if 'f' in (sty(x), sty(y)) else s.sel(s.cmp('<', x, y), x, y))
        def mx(x, y): return g.op('max', s.tof(x), s.tof(y)) if 'f' in (sty(x), sty(y)) else s.sel(s.cmp('<', x, y), y, x)
        if name in ('floor', 'fract', 'sqrt', 'log2'): return E(s.f1(name), a[0])
        if name == 'abs': return E(lambda x: g.op('abs', x) if sty(x) == 'f' else s.sel(s.cmp('<', x, 0), g.op('ineg', x), x), a[0])
        if name == 'sign': return E(lambda x: s.sel(s.cmp('<', x, 0.0), -1.0, s.sel(s.cmp('<', 0.0, x), 1.0, 0.0)), a[0])
        if name == 'ceil': return E(lambda x: g.op('neg', g.op('floor', g.op('neg', s.tof(x)))), a[0])
        if name == 'round': return E(lambda x: g.op('floor', g.op('add', s.tof(x), 0.5)), a[0])
        if name == 'trunc': return E(lambda x: s.tof(s.toi(s.tof(x))), a[0])
        if name == 'inversesqrt': return E(lambda x: g.op('div', 1.0, g.op('sqrt', s.tof(x))), a[0])
        if name == 'radians': return E(lambda x: g.op('mul', s.tof(x), math.pi / 180), a[0])
        if name == 'degrees': return E(lambda x: g.op('mul', s.tof(x), 180 / math.pi), a[0])
        if name in ('sin', 'cos', 'tan', 'exp', 'exp2', 'log', 'pow', 'atan', 'asin', 'acos'):
            def known(*xs):
                if any(isinstance(x, S) for x in xs): raise Err(f'{name} of a number that is not known until the program runs')
                return float(getattr(math, name)(*xs)) if name != 'exp2' else 2.0 ** xs[0]
            if name == 'pow' and not isinstance(a[1], (S, V)) and float(a[1]) == 2.0: return E(lambda x: g.op('mul', s.tof(x), s.tof(x)), a[0])
            return E(known, *a)
        if name == 'min': return E(mn, a[0], a[1])
        if name == 'max': return E(mx, a[0], a[1])
        if name == 'clamp': return E(lambda x, lo, hi: mn(mx(x, lo), hi), *a)
        if name == 'mix':
            if sty(a[2].c[0] if isinstance(a[2], V) else a[2]) == 'b': return E(lambda x, y, t: s.sel(t, y, x), *a)
            return E(lambda x, y, t: g.op('add', s.tof(x), g.op('mul', g.op('sub', s.tof(y), s.tof(x)), s.tof(t))), *a)
        if name == 'step': return E(lambda e, x: s.sel(s.cmp('<', x, e), 0.0, 1.0), a[0], a[1])
        if name == 'smoothstep':
            def ss(e0, e1, x):
                t = mn(mx(g.op('div', g.op('sub', s.tof(x), s.tof(e0)), g.op('sub', s.tof(e1), s.tof(e0))), 0.0), 1.0)
                return g.op('mul', g.op('mul', t, t), g.op('sub', 3.0, g.op('mul', 2.0, t)))
            return E(ss, *a)
        if name == 'mod': return E(lambda x, y: s.ar('%', s.tof(x), s.tof(y)), a[0], a[1])
        if name == 'dot': return s.dot(s.flat([a[0]]), s.flat([a[1]]))
        if name == 'length': return g.op('sqrt', s.tof(s.dot(s.flat([a[0]]), s.flat([a[0]]))))
        if name == 'distance': d = s.binop('-', a[0], a[1]); return g.op('sqrt', s.tof(s.dot(s.flat([d]), s.flat([d]))))
        if name == 'normalize':
            n = g.op('sqrt', s.tof(s.dot(s.flat([a[0]]), s.flat([a[0]])))); return E(lambda x: g.op('div', s.tof(x), n), a[0])
        if name == 'cross':
            x, y = a[0].c, a[1].c; m = lambda p, q: s.ar('*', p, q)
            return V([s.ar('-', m(x[1], y[2]), m(x[2], y[1])), s.ar('-', m(x[2], y[0]), m(x[0], y[2])), s.ar('-', m(x[0], y[1]), m(x[1], y[0]))])
        if name in ('any', 'all'):
            r = name == 'all'
            for x in a[0].c: r = g.op('and' if name == 'all' else 'or', r, s.tob(x))
            return r
        if name == 'not': return E(lambda x: g.op('not', s.tob(x)), a[0])
        if name in ('lessThan', 'lessThanEqual', 'greaterThan', 'greaterThanEqual', 'equal', 'notEqual'):
            op = {'lessThan': '<', 'lessThanEqual': '<=', 'greaterThan': '>', 'greaterThanEqual': '>=', 'equal': '==', 'notEqual': '!='}[name]
            return E(lambda x, y: s.cmp(op, x, y), a[0], a[1])
        if name in ('dFdx', 'dFdy', 'fwidth'):
            if s.stage != 'fragment': raise Err('a slope asked for outside a fragment program')
            s.next = True
            dx = lambda x: g.op('sub', s.tof(s.shift(x, 'ax')), s.tof(x)); dy = lambda x: g.op('sub', s.tof(s.shift(x, 'ay')), s.tof(x))
            if name == 'fwidth': return E(lambda x: g.op('add', g.op('abs', dx(x)), g.op('abs', dy(x))), a[0])
            return E(dx if name == 'dFdx' else dy, a[0])
        if name in ('texture', 'textureLod', 'textureGrad', 'textureProj', 'texelFetch', 'textureSize'): return s.texture(name, a)
        raise Err(f'{name} is a word this does not know')
    def shift(s, x, which):
        if not isinstance(x, S): return x
        memo = s.shifted.setdefault(which, {})
        if x.n not in memo:
            op, ty, a = s.g.nodes[x.n]
            if op == 'in': memo[x.n] = s.g.mk('in', ty, (which, a[0][1])) if a[0][0] == 'a' else x
            else:
                b = tuple(s.shift(y, which) for y in a)
                memo[x.n] = x if all(p is q for p, q in zip(a, b)) else s.g.mk(op, ty, *b)
        return memo[x.n]
    def smp(s, slot, f): return s.g.mk('in', 'i', ('smp', slot, f))
    def level(s, sm, lod):
        g = s.g; top = g.op('isub', s.smp(sm.slot, 3), 1)
        l = s.toi(g.op('floor', g.op('add', s.tof(lod), 0.5)))
        l = s.sel(s.cmp('<', l, 0), 0, l)
        return s.sel(s.cmp('<', top, l), top, l)
    def texture(s, name, a):
        g = s.g; sm = a[0]
        if not isinstance(sm, Smp): raise Err('a texture was asked of something that is none')
        if name == 'textureSize': return V([s.smp(sm.slot, 1), s.smp(sm.slot, 2)])
        face = 0; lod = 0; mode = 'tex'
        if sm.kind.endswith('Buffer'):
            if sm.kind != 'isamplerBuffer' or name != 'texelFetch': raise Err('a row of numbers read in a way this does not know')
            n = g.mk('samp', 'i', ('s', sm.slot, 'row', 0), s.toi(a[1]), 0, 0, 0)
            return V([g.mk('chan', 'i', n, 0), 0, 0, 1])
        if name == 'texelFetch':
            mode = 'fetch'; u, v = s.toi(a[1].c[0]), s.toi(a[1].c[1]); lod = s.toi(a[2]) if len(a) > 2 else 0
        elif sm.cube:
            x, y, z = [s.tof(c) for c in a[1].c]; ab = lambda q: g.op('abs', q); ax, ay, az = ab(x), ab(y), ab(z); neg = lambda q: g.op('neg', q)
            isx = g.op('and', g.op('le', ay, ax), g.op('le', az, ax)); isy = g.op('and', g.op('not', isx), g.op('le', az, ay))
            px, py, pz = g.op('lt', 0.0, x), g.op('lt', 0.0, y), g.op('lt', 0.0, z)
            ma = s.sel(isx, ax, s.sel(isy, ay, az))
            sc = s.sel(isx, s.sel(px, neg(z), z), s.sel(isy, x, s.sel(pz, x, neg(x))))
            tc = s.sel(isx, neg(y), s.sel(isy, s.sel(py, z, neg(z)), neg(y)))
            face = s.sel(isx, s.sel(px, 0, 1), s.sel(isy, s.sel(py, 2, 3), s.sel(pz, 4, 5)))
            half = lambda q: g.op('mul', g.op('add', g.op('div', q, ma), 1.0), 0.5)
            u, v = half(sc), half(tc)
        else:
            c = a[1].c
            if name == 'textureProj': u, v = g.op('div', s.tof(c[0]), s.tof(c[-1])), g.op('div', s.tof(c[1]), s.tof(c[-1]))
            else: u, v = s.tof(c[0]), s.tof(c[1])
            if name == 'textureLod': lod = s.level(sm, a[2])
            elif name == 'textureGrad':
                w, h = s.tof(s.smp(sm.slot, 1)), s.tof(s.smp(sm.slot, 2))
                sq = lambda d: g.op('add', g.op('mul', g.op('mul', s.tof(d.c[0]), w), g.op('mul', s.tof(d.c[0]), w)), g.op('mul', g.op('mul', s.tof(d.c[1]), h), g.op('mul', s.tof(d.c[1]), h)))
                lod = s.level(sm, g.op('mul', 0.5, g.op('log2', g.op('max', sq(a[2]), sq(a[3])))))
        n = g.mk('samp', 'i', ('s', sm.slot, mode, int(sm.cube)), u, v, lod, face)
        return V([g.mk('chan', 'f', n, k) for k in range(4)])

# ---------------------------------------------------------------- the braid, written in glean
FMT = {'add': '{0} + {1}', 'sub': '{0} - {1}', 'mul': 'mulq({0}, {1})', 'div': 'divq({0}, {1})', 'neg': '0 - {0}', 'min': 'least({0}, {1})', 'max': 'most({0}, {1})',
       'abs': 'size({0})', 'floor': '{0} & (-4294967296)', 'fract': '{0} & 4294967295', 'sqrt': 'sqrtq({0})', 'log2': 'log2q({0})', 'hyp': 'hypq({0}, {1})', 'rootmul': 'rootq({0}, {1})',
       'lt': '{0} < {1}', 'le': '{0} <= {1}', 'eq': '{0} == {1}', 'ne': '{0} != {1}', 'ilt': '{0} < {1}', 'ile': '{0} <= {1}', 'ieq': '{0} == {1}', 'ine': '{0} != {1}',
       'sel': '{0} ? {1} : {2}', 'and': '{0} & {1}', 'or': '{0} | {1}', 'not': '1 - {0}', 'itof': '{0} * 4294967296', 'ftoi': '{0} / 4294967296',
       'iadd': '{0} + {1}', 'isub': '{0} - {1}', 'imul': '{0} * {1}', 'idiv': 'parts({0}, {1})', 'imod': 'rest({0}, {1})', 'ishl': '{0} << {1}', 'ishr': '{0} >> {1}',
       'iand': '{0} & {1}', 'ior': '{0} | {1}', 'ixor': '{0} ^ {1}', 'ineg': '0 - {0}'}
FNS = ['least(x, y) = x < y ? x : y', 'most(x, y) = x > y ? x : y', 'size(x) = x < 0 ? 0 - x : x', 'parts(x, y) = y == 0 ? 0 : x / y', 'rest(x, y) = y == 0 ? 0 : x % y',
       'wrap(i, n, m) = m == 0 ? ((i % n) + n) % n : (i < 0 ? 0 : (i >= n ? n - 1 : i))', 'held(i, n) = i < 0 ? 0 : (i >= n ? n - 1 : i)',
       'span(n, l) = (n >> l) > 1 ? n >> l : 1', 'shade(x, k) = (((x >> (8 * k)) & 255) * 4294967296 + 254) / 255']
TEX = 1 << 20

def lit(x):
    v = int(x) if isinstance(x, (bool, int)) else int(round(x * ONE))
    if not -(1 << 62) < v < (1 << 62): raise Err('a number too large to hold')
    return str(v) if v >= 0 else f'(-{-v})'

def write(I, name):
    """the reachable numbers, each given a wire, and the instructions that bring them there"""
    g = I.g; outs = []
    for oname, t, flat in I.outs:
        v = I.scopes[0][oname].v
        for i, x in enumerate(I.flat([v]) if not isinstance(v, A) else I.flat(v.items)): outs.append((oname, i, sty(x), flat, x))
    if I.stage == 'fragment': outs.append(('discard', 0, 'b', True, I.discard.v))
    need = set(); stack = [x.n for *_, x in outs if isinstance(x, S)]
    while stack:
        n = stack.pop()
        if n in need: continue
        need.add(n); stack += [y.n for y in g.nodes[n][2] if isinstance(y, S)]
    if os.environ.get('BRAID_ALL'): outs = [(f'n{n}', 0, g.nodes[n][1], True, S(n, g.nodes[n][1])) for n in sorted(need) if g.nodes[n][0] not in ('in', 'samp')]      # every number, to find where two machines part
    wire = {}; nw = 0; st = []
    def src(x):
        if not isinstance(x, S): return lit(x)
        op, ty, a = g.nodes[x.n]
        if op == 'in':
            k = a[0]
            return f'{k[0]}[{k[1]}]' if k[0] != 'smp' else f'smp[{k[1]}, {k[2]}]'
        if op == 'chan': return f't[{wire[a[0].n] + a[1]}]'
        return f't[{wire[x.n]}]'
    def new(k=1):
        nonlocal nw; nw += k; return nw - k
    for n in sorted(need):
        op, ty, a = g.nodes[n]
        if op in ('in', 'chan'): continue
        if op != 'samp':
            wire[n] = new(); st.append(f't[{wire[n]}] ^= ' + FMT[op].format(*[src(x) for x in a])); continue
        (_, slot, mode, cube), u, v, lod, face = a
        base = wire[n] = new(4); L = src(lod); S_ = f'smp[{slot}, '
        w, h, b = new(), new(), new()
        st += [f't[{w}] ^= span({S_}1], {L})', f't[{h}] ^= span({S_}2], {L})']
        if cube: fo = new(); fb = new(); st += [f't[{fo}] ^= {src(face)} * {S_}1] * {S_}2]', f't[{fb}] ^= lvl[{slot}, {L}] + t[{fo}]']
        st.append(f't[{b}] ^= ' + (f't[{fb}]' if cube else f'lvl[{slot}, {L}]'))
        def fetch(x, y, into, block):
            r, ad, tx = new(), new(), new()
            block += [f't[{r}] ^= {y} * t[{w}]', f't[{ad}] ^= t[{b}] + t[{r}] + {x}', f't[{tx}] ^= tex[t[{ad}]]']
            if into is not None: block += [f't[{into + k}] ^= shade(t[{tx}], {k})' for k in range(4)]
            return tx
        if mode == 'row':
            x, ad, tx = new(), new(), new()
            st += [f't[{x}] ^= held({src(u)}, {S_}1])', f't[{ad}] ^= t[{b}] + t[{x}]', f't[{tx}] ^= tex[t[{ad}]]', f't[{base}] ^= ((t[{tx}] & 255) ^ 128) - 128']; continue
        if mode == 'fetch':
            x, y = new(), new()
            st += [f't[{x}] ^= held({src(u)}, t[{w}])', f't[{y}] ^= held({src(v)}, t[{h}])']; fetch(f't[{x}]', f't[{y}]', base, st); continue
        fx, fy = new(), new()
        st += [f't[{fx}] ^= {src(u)} * t[{w}]', f't[{fy}] ^= {src(v)} * t[{h}]']
        near = []; x, y = new(), new()
        near += [f't[{x}] ^= wrap(t[{fx}] >> 32, t[{w}], {S_}6])', f't[{y}] ^= wrap(t[{fy}] >> 32, t[{h}], {S_}7])']; fetch(f't[{x}]', f't[{y}]', base, near)
        lin = []; gx, gy, x0, x1, y0, y1, wx, wy = [new() for _ in range(8)]
        lin += [f't[{gx}] ^= t[{fx}] - 2147483648', f't[{gy}] ^= t[{fy}] - 2147483648',
                f't[{x0}] ^= wrap(t[{gx}] >> 32, t[{w}], {S_}6])', f't[{x1}] ^= wrap((t[{gx}] >> 32) + 1, t[{w}], {S_}6])',
                f't[{y0}] ^= wrap(t[{gy}] >> 32, t[{h}], {S_}7])', f't[{y1}] ^= wrap((t[{gy}] >> 32) + 1, t[{h}], {S_}7])',
                f't[{wx}] ^= t[{gx}] & 4294967295', f't[{wy}] ^= t[{gy}] & 4294967295']
        tx = [fetch(f't[{p}]', f't[{q}]', None, lin) for q in (y0, y1) for p in (x0, x1)]
        for k in range(4):
            c = [new() for _ in range(4)]; top, bot = new(), new()
            lin += [f't[{c[j]}] ^= shade(t[{tx[j]}], {k})' for j in range(4)]
            lin += [f't[{top}] ^= t[{c[0]}] + mulq(t[{c[1]}] - t[{c[0]}], t[{wx}])', f't[{bot}] ^= t[{c[2]}] + mulq(t[{c[3]}] - t[{c[2]}], t[{wx}])',
                    f't[{base + k}] ^= t[{top}] + mulq(t[{bot}] - t[{top}], t[{wy}])']
        st.append(('when', f'{S_}4] == 0', near)); st.append(('when', f'{S_}4] != 0', lin))
    # the law, in parts small enough to be read at a glance
    chunks = [[]]; count = 0
    for x in st:
        k = 1 if isinstance(x, str) else len(x[2])
        if count + k > 40 and chunks[-1]: chunks.append([]); count = 0
        chunks[-1].append(x if isinstance(x, str) else f'when {x[1]} {{ ' + '  '.join(x[2]) + ' }'); count += k
    ns = len(I.samplers); uses = lambda r: any(re.search(r'\b%s\[' % r, x if isinstance(x, str) else ' '.join(x[2])) for x in st) or any(isinstance(x, S) and src(x).startswith(r + '[') for *_, x in outs)
    L = ['import glean.speak', 'open glean', 'set_option maxRecDepth 8192', '',
         f'/-! {name}: a {I.stage} program of the game as a braid. {len(st)} instructions on {nw} wires. it is handed {len(I.a)} numbers and {len(I.u)} that hold for a whole draw, and hands on {len(outs)} -/',
         '', 'world prog closed where', '  registers',
         f'    a[k < {max(1, len(I.a))}] : i64']
    if I.next: L += [f'    ax[k < {max(1, len(I.a))}] : i64', f'    ay[k < {max(1, len(I.a))}] : i64']
    L += [f'    u[k < {max(1, len(I.u))}] : i64']
    if ns: L += [f'    smp[s < {ns}, f < 8] : i64', f'    lvl[s < {ns}, l < 16] : i64', f'    tex[i < {TEX}] : u32']
    L += [f'    out[k < {max(1, len(outs))}] : i64']
    if nw: L += ['    t[k] : i64 lent']
    L += ['  fns'] + ['    ' + f for f in FNS] + ['']
    for j, c in enumerate(chunks): L.append(f'part c{j} of prog {{ ' + '  '.join(c) + ' }')
    L.append('part braid of prog { ' + '  '.join(f'do c{j}' for j in range(len(chunks)) if chunks[j]) + ' }')
    reads = '  '.join(f'out[{k}] ^= {src(x)}' for k, (*_, x) in enumerate(outs))
    L.append('/-- the braid is done on borrowed wires, what was asked is read, and the braid is undone -/')
    L.append(f'law runs() of prog {{ borrow t[{nw}] {{ do braid  {reads}  undo braid }} }}' if nw and st else f'law runs() of prog {{ {reads} }}')
    L.append('def main : IO Unit := speak "" prog [runs.c]')
    face = {'stage': I.stage, 'handed': [{'name': n, 'part': i, 'kind': b, 'flat': f} for n, i, b, f in I.a],
            'draw': [{'name': n, 'part': i, 'kind': b, 'block': bl, 'at': off} for n, i, b, bl, off in I.u],
            'blocks': [{'name': n, 'bytes': size, 'members': [{'name': m, 'type': t, 'at': o} for m, t, o in laid]} for n, laid, size in I.blocks],
            'samplers': [{'name': n, 'kind': t} for n, t in I.samplers],
            'hands on': [{'name': n, 'part': i, 'kind': b, 'flat': f} for n, i, b, f, _ in outs],
            'neighbours': I.next, 'instructions': len(st), 'wires': nw, 'notes': sorted(set(I.notes))}
    return '\n'.join(L) + '\n', face, outs, sorted(need)

# ---------------------------------------------------------------- held against a float machine
EDGE = []
def texel(i):
    x = (i * 2654435761 + 12345) & 0xffffffff; x ^= (x << 13) & 0xffffffff; x ^= x >> 17; x ^= (x << 5) & 0xffffffff
    return x
def sample(mode, cube, P, slot, u, v, lod, face):
    w = max(1, P[slot][1] >> lod); h = max(1, P[slot][2] >> lod); b = P['lvl'][slot][lod] + (face * P[slot][1] * P[slot][2] if cube else 0)
    wr = lambda i, n, m: i % n if m == 0 else min(max(i, 0), n - 1)
    ch = lambda t: [((t >> (8 * k)) & 255) / 255.0 for k in range(4)]
    if mode == 'row': return [((texel(P['lvl'][slot][0] + min(max(u, 0), P[slot][1] - 1)) & 255) ^ 128) - 128, 0, 0, 1]
    if mode == 'fetch': return ch(texel(b + min(max(v, 0), h - 1) * w + min(max(u, 0), w - 1)))
    fx, fy = u * w, v * h
    if P[slot][4] == 0 and min(abs(fx - round(fx)), abs(fy - round(fy))) < 1e-6: EDGE.append(1)          # on the line between two texels: no machine is right
    if P[slot][4] == 0: return ch(texel(b + wr(math.floor(fy), h, P[slot][7]) * w + wr(math.floor(fx), w, P[slot][6])))
    gx, gy = fx - 0.5, fy - 0.5; x0, y0 = math.floor(gx), math.floor(gy); wx, wy = gx - x0, gy - y0
    c = [ch(texel(b + wr(y, h, P[slot][7]) * w + wr(x, w, P[slot][6]))) for y in (y0, y0 + 1) for x in (x0, x0 + 1)]
    return [(c[0][k] + (c[1][k] - c[0][k]) * wx) + ((c[2][k] + (c[3][k] - c[2][k]) * wx) - (c[0][k] + (c[1][k] - c[0][k]) * wx)) * wy for k in range(4)]
def floats(g, need, H):
    val = {}
    def get(x): return val[x.n] if isinstance(x, S) else x
    for n in need:
        op, ty, a = g.nodes[n]
        if op == 'in': k = a[0]; val[n] = H[k[0]][k[1]] if k[0] != 'smp' else H['smp'][k[1]][k[2]]
        elif op == 'samp': (_, slot, mode, cube), u, v, lod, face = a; val[n] = sample(mode, cube, H['smp'], slot, get(u), get(v), get(lod), get(face))
        elif op == 'chan': val[n] = val[a[0].n][a[1]]
        else: val[n] = FOLD[op](*[get(x) for x in a])
    return get

def hand(I, rng, k):
    """numbers a program of this kind might be handed: enough like the game's to keep it away from the edge of what it can hold"""
    def unitv():
        v = [rng.uniform(-1, 1) for _ in range(3)]; n = math.sqrt(sum(x * x for x in v)) or 1.0; return [x / n for x in v]
    def mat(name):
        if re.search(r'proj', name, re.I):
            if k % 2:
                f = 1 / math.tan(math.radians(rng.uniform(50, 90)) / 2); asp = 16 / 9; n_, fa = 0.05, rng.uniform(200, 800)
                return [f / asp, 0, 0, 0, 0, f, 0, 0, 0, 0, (fa + n_) / (n_ - fa), -1, 0, 0, 2 * fa * n_ / (n_ - fa), 0]
            w, h = 1280.0, 720.0; return [2 / w, 0, 0, 0, 0, -2 / h, 0, 0, 0, 0, -2 / 21000, 0, -1, 1, -1000 / 21000 - 1, 1]
        if re.search(r'modelview|view', name, re.I):
            y, p = rng.uniform(-3, 3), rng.uniform(-1.2, 1.2); cy, sy, cp, sp = math.cos(y), math.sin(y), math.cos(p), math.sin(p)
            return [cy, sp * sy, -cp * sy, 0, 0, cp, sp, 0, sy, -sp * cy, cp * cy, 0, rng.uniform(-4, 4), rng.uniform(-4, 4), rng.uniform(-30, -2), 1]
        m = [1.0 if i % 5 == 0 else 0.0 for i in range(16)]; m[12], m[13] = rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2); return m
    def one(name, part, kind, size):
        if kind == 'b': return rng.random() < 0.5
        if kind == 'i': return rng.randrange(0, 6) if re.search(r'vertexid', name, re.I) else rng.randrange(0, 240)
        if re.search(r'start', name, re.I): return rng.uniform(4, 40)
        if re.search(r'end', name, re.I): return rng.uniform(60, 250)
        if re.search(r'color|modulator|alpha', name, re.I): return rng.uniform(0.05, 1)
        if re.search(r'(screen|in|out)size', name, re.I): return [1280.0, 720.0, 1.0, 1.0][part % 4]
        if re.search(r'cellsize', name, re.I): return [12.0, 4.0, 12.0][part % 3]
        if re.search(r'radius|width', name, re.I): return rng.uniform(1, 6)
        if re.search(r'time|progress|factor', name, re.I): return rng.uniform(0, 1)
        if re.search(r'fragcoord', name, re.I): return [rng.randrange(0, 1280) + 0.5, rng.randrange(0, 720) + 0.5, rng.uniform(0.1, 0.9), 1.0][part]
        if re.search(r'^uv|texcoord|coord', name, re.I): return rng.uniform(0.02, 0.98)
        if re.search(r'position|pos|offset', name, re.I): return rng.uniform(-8, 8)
        if re.search(r'distance', name, re.I): return rng.uniform(1, 120)
        return rng.uniform(-1, 1)
    H = {'a': [], 'u': [], 'ax': [], 'ay': []}
    groups = {}
    for kind_, rows in (('a', I.a), ('u', I.u)):
        for row in rows: groups.setdefault((kind_, row[0]), []).append(row)
    for (kind_, name), rows in groups.items():
        n = len(rows); kind = rows[0][2]
        if n == 16 and kind == 'f': vals = mat(name)
        elif n == 3 and kind == 'f' and re.search(r'normal|direction', name, re.I): vals = unitv()
        else: vals = [one(name, i, kind, n) for i in range(n)]
        H[kind_] += vals
        if kind_ == 'a':
            for which, d in (('ax', 0), ('ay', 1)):
                if re.search(r'fragcoord', name, re.I): H[which] += [vals[0] + (d == 0), vals[1] + (d == 1), vals[2], vals[3]]
                else: H[which] += [v + rng.uniform(-0.004, 0.004) if kind == 'f' and not rows[0][3] else v for v in vals]
    S_ = {}; lv = {}
    for slot, (name, t) in enumerate(I.samplers):
        size = 16 if t == 'samplerCube' else 4096 if t.endswith('Buffer') else 64; base = slot * 32768; offs = []; o = base
        for l in range(16): offs.append(o); o += (max(1, size >> l) ** 2) * (6 if t == 'samplerCube' and l == 0 else 1)
        S_[slot] = [base, size, size, 1 if t == 'samplerCube' else 4, rng.randrange(2), 0, rng.randrange(2), rng.randrange(2)]; lv[slot] = offs
    S_['lvl'] = lv; H['smp'] = S_
    return H

def compile_source(text, defines=None):
    D = dict(defines or {})
    unit = Parser(lex(preprocess(text, D), D)).unit()
    names = {d[2] for d in unit if d[0] == 'func'}; gl = {d[3] for d in unit if d[0] == 'gvar'}
    stage = 'vertex' if re.search(r'\bgl_Position\b', text) else 'fragment'
    return Interp(unit, stage)

DRIVER = r'''#include "%(name)s.inc"
#include <stdio.h>
static prog W;
static int take(long long *v) { return scanf("%%lld", v) == 1; }
int main(void) {
    long long v; int left = 0, lines = 0;
#if %(ns)d
    for (unsigned i = 0; i < %(tex)d; i++) { unsigned x = i * 2654435761u + 12345u; x ^= x << 13; x ^= x >> 17; x ^= x << 5; W.tex[i] = x; }
#endif
    for (;;) {
        if (!take(&v)) break;
        W.a[0] = v; for (int k = 1; k < %(na)d; k++) { take(&v); W.a[k] = v; }
#if %(next)d
        for (int k = 0; k < %(na)d; k++) { take(&v); W.ax[k] = v; }
        for (int k = 0; k < %(na)d; k++) { take(&v); W.ay[k] = v; }
#endif
        for (int k = 0; k < %(nu)d; k++) { take(&v); W.u[k] = v; }
#if %(ns)d
        for (int s = 0; s < %(ns)d; s++) for (int f = 0; f < 8; f++) { take(&v); W.smp[s][f] = v; }
        for (int s = 0; s < %(ns)d; s++) for (int f = 0; f < 16; f++) { take(&v); W.lvl[s][f] = v; }
#endif
        runs(&W);
        for (int k = 0; k < %(no)d; k++) printf("%%lld ", (long long)W.out[k]);
        printf("\n");
        runs_back(&W);
        for (int k = 0; k < %(no)d; k++) left += W.out[k] != 0;
        lines++;
    }
    printf("%%d handed, %%d left behind\n", lines, left);
    return left != 0;
}
'''

def main():
    args = sys.argv[1:]; out = Path('.'); nvec = 64; given = None; files = []
    while args:
        x = args.pop(0)
        if x == '--out': out = Path(args.pop(0))
        elif x == '--vectors': nvec = int(args.pop(0))
        elif x == '--name': given = args.pop(0)
        else: files.append(Path(x))
    out.mkdir(parents=True, exist_ok=True); ok = bad = 0; why = {}
    for f in files:
        text = f.read_text(errors='replace'); name = given or 'p' + hashlib.sha256(text.encode()).hexdigest()[:12]
        try:
            I = compile_source(text)
            law, face, outs, need = write(I, name)
        except Err as e:
            bad += 1; why.setdefault(str(e), []).append(name); print(f'{name}: not written: {e}'); continue
        except RecursionError:
            bad += 1; why.setdefault('too deep', []).append(name); print(f'{name}: not written: too deep'); continue
        rng = random.Random(int(hashlib.sha256(name.encode()).hexdigest()[:8], 16)); rows = []; want = []
        for k in range(nvec):
            for _ in range(20):                          # numbers that put a sample on the line between two texels are drawn again
                del EDGE[:]; H = hand(I, rng, k); get = floats(I.g, need, H)
                if not EDGE: break
            q = lambda v, kind: int(v) if kind != 'f' else int(round(v * ONE))
            row = [q(v, r[2]) for v, r in zip(H['a'], I.a)] or [0]
            if I.next: row += [q(v, r[2]) for v, r in zip(H['ax'], I.a)] + [q(v, r[2]) for v, r in zip(H['ay'], I.a)]
            row += [q(v, r[2]) for v, r in zip(H['u'], I.u)]
            for slot in range(len(I.samplers)): row += H['smp'][slot]
            for slot in range(len(I.samplers)): row += H['smp']['lvl'][slot]
            rows.append(' '.join(map(str, row))); want.append([float(get(x)) for *_, x in outs])
        (out / f'{name}.lean').write_text(law); (out / f'{name}.vec').write_text('\n'.join(rows) + '\n')
        (out / f'{name}.c').write_text(DRIVER % {'name': name, 'ns': len(I.samplers), 'tex': TEX, 'na': max(1, len(I.a)), 'nu': len(I.u), 'next': int(I.next), 'no': max(1, len(outs))})
        face['want'] = want; (out / f'{name}.json').write_text(json.dumps(face))
        ok += 1; print(f"{name}: {face['stage']}, {face['instructions']} instructions on {face['wires']} wires, handed {len(I.a)} and {len(I.u)}, hands on {len(outs)}" + (', ' + '; '.join(face['notes']) if face['notes'] else ''))
    print(f'{ok} written and {bad} not')
    for k, v in sorted(why.items(), key=lambda x: -len(x[1])): print(f'  {len(v)}: {k}')

if __name__ == '__main__': main()
