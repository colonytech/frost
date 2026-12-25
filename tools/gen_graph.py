"""writes graph.json for the launcher that is the driver. every call the game was seen to make is a node. the json is the graph; this only saves typing it."""
import json, re, sys
from pathlib import Path
root = Path(__file__).resolve().parents[1]
t = (root / 'trace/title.txt').read_text()
def row(key):
    line = next(l for l in t.splitlines() if l.startswith(key + ':'))
    return [(a.rsplit(' ', 1)[0], int(a.rsplit(' ', 1)[1])) for a in line.split(':', 1)[1].strip().split(', ')]
snake = lambda s: re.sub(r'(?<=[a-z0-9])(?=[A-Z])', '_', s).lower()

T = {
 "probe": "measured on the game itself: minecraft java 1.21.11 on fabric loader 0.20.1, started on probe/probe.c in place of its window library and its gpu driver (trace/title.txt)",
 "a0": "contraction of a flow: where the look respects the flow, the look after n steps is n reduced steps after the look (aquarius 2.2.0, theorem a0)",
 "braid.reading": "what places say together is brought to any one of them, read there, and the same steps backwards return them as they were (ternary braiding of ordered dimensions, theorem 1, proved in lean: 10.5281/zenodo.25585728)",
 "a14,a15,a22a": "compute, copy and uncompute erases nothing, and vessel turns are bijections of the register (theorems a14, a15, a22a)",
 "a19,c8.1": "switching at rest does no work, and with n nested channels behind one boundary the boundary's energy is the same for every n (theorem a19, corollary 8.1)",
 "a20": "a bijective interior, an inner readout, overlays that uncompute with zero drift (theorem a20)",
 "a23": "dyadic apertures partition the line with no gap and no overlap (theorem a23)",
 "a24": "order-independent union and exact conservation with carries (theorem a24)",
 "softerspace": "softspace nests to any depth, each level with its own signed clock; interior erasure is zero at every depth (draft-lmtlssss-softspace-04)",
 "ledger": "erasure, contraction, fanout, source coding and wall-plug power stand in separate columns and are never added (draft-lmtlssss-softspace-04, section 4)",
 "qbit.state": "any state is laid on nested coordinates and recovered exactly at every depth (qbit f524b4e, proofs/lean/state.lean)",
 "glean.returns": "every law that loses nothing comes back to the bytes it left (glean, step.lean)",
 "glean.nest": "a law run in every world of a nest is a gate on qbit's coordinates, and its way back is the inverse gate, at every depth (glean, protocol.lean)",
 "glean.sight": "where what an observer keeps has a law of its own, only what he keeps is moved (glean, protocol.lean)",
}
N = []
def node(id, of, does, by, gate, needs=(), erases="0 bits", measures=None):
    n = {"id": id, "of": of, "does": does}
    if needs: n["needs"] = list(needs)
    n.update(by=list(by), erases=erases)
    if measures: n["measures"] = measures
    n["gate"] = gate
    N.append(n)
def says(argv, regex): return {"run": argv, "says": regex}
IN = "bytes in at the boundary; what they replace leaves there"
OUT = "one frame of pixels out"
SHAPE = r"[0-9]+ frames, [0-9]+ device calls and [0-9]+ window calls, [0-9]+ programs$"

node("p.names", "measure", "the names the game's own bindings look up: 128 for the window and 345 for the device", ["probe"], says(["python3", "tools/trace.py", "names"], r"^names: 128 window and 345 device$"), measures="names looked up")
node("p.title", "measure", "the game starts on the probe library and reaches a steady title screen, and every call it makes is written down", ["probe"], says(["python3", "tools/trace.py", "title"], r"^title: " + SHAPE), needs=["p.names"], measures="frames, calls and programs")
node("p.world", "measure", "the same inside a world: terrain, sky, creatures, the hand", ["probe"], says(["python3", "tools/trace.py", "world"], r"^world: " + SHAPE), needs=["p.title"], measures="frames, calls and programs")
node("p.server", "measure", "the same on a server, through a fight", ["probe"], says(["python3", "tools/trace.py", "server"], r"^server: " + SHAPE), needs=["p.world"], measures="frames, calls and programs")

# softpoint: the window, the keys and the clock
W = "law/point.lean"
node("w.world", "softpoint", "the window, the keys, the pointer and the clock are one closed world: touch records in a ring, and every setting a register taken from what it was to what it is", ["glean.returns", "qbit.state"], {"seal": W, "laws": ["touches", "leaves", "presses", "clicks", "moves", "sets", "hooks", "tells"]}, needs=["p.title"], erases="0 bits; every byte is a register's")
node("w.printed", "softpoint", "native/point.inc is, byte for byte, what the law prints today", ["glean.returns"], {"printed": "native/point.inc", "from": W}, needs=["w.world"])
touch = {"PollEvents", "WaitEventsTimeout"}
for name, count in row("window"):
    erases = "touch records in, the same whatever they set going" if name in touch else OUT if name == "SwapBuffers" else "0 bits"
    node("w." + name, "softpoint", f"glfw{name}: the game calls it {count:,} times before its title screen is steady", ["probe", "glean.returns"], says(["python3", "tools/point.py", name], rf"^{name}: answered, by .*, world closed$"), needs=["w.printed"], erases=erases)
node("w.run", "softpoint", "the game on softpoint on the laptop's own screen: a world made and entered, walked and looked around by the machine's own keys and mouse, the pause screen, and out", ["probe", "a14,a15,a22a"],
     says(["python3", "tools/trace.py", "point-world"], r"^point-world: [0-9]+ frames, [0-9]+ records in, [0-9]+ handed on, 0 turned away, screen 2560 by 1080 at 75 set by softpoint, device .+$"),
     needs=["w." + n for n, _ in row("window")], erases="one touch record in for each thing the machine said", measures="frames, records, the screen's mode and the device that drew")
node("w.device", "softpoint", "the frame that goes out is liquidlight's and not the gpu's", ["a20"], says(["python3", "tools/trace.py", "point-own"], r"^point-own: .* device liquidlight$"), needs=["w.run", "d.blit"], erases=OUT, measures="the device that drew")

# liquidlight: the device
D = "law/light.lean"
node("d.world", "liquidlight", "the whole device is one closed world: its settings, buffers, textures, targets and programs are registers", ["glean.returns", "qbit.state"], {"seal": D}, needs=["p.title"], erases="0 bits; every byte is a register's")
sent = {"TexImage2D", "TexSubImage2D", "BufferData", "BufferSubData", "MapBufferRange", "UnmapBuffer", "ShaderSource"}
for name, count in row("device"):
    node("d." + name, "liquidlight", f"gl{name}: the game calls it {count:,} times before its title screen is steady", ["probe", "glean.returns"], {"seal": D, "laws": [snake(name)]}, needs=["d.world"], erases=IN if name in sent else "0 bits")
for name, count in row("blocks"):
    node("d.block." + name, "liquidlight", f"the block {name}, bound {count} times: its fields are registers the programs read", ["probe", "glean.returns"], {"seal": D, "fns": [snake(name)]}, needs=["d.GetUniformBlockIndex", "d.UniformBlockBinding", "d.BindBufferRange"])
# the game's own programs, read once and written as braids: a place takes what other places say, and they are left as they were
B = lambda word, pattern: says(["python3", "tools/braids.py", word], pattern)
node("d.braid", "liquidlight", "the one instruction: on borrowed wires a place takes what other places say, the answer is read, and the same steps back return the wires", ["braid.reading", "glean.returns"], B("closed", r"^closed: [0-9]+ of [0-9]+ are laws of a closed world, read by glean 0\.[6-9]\.[0-9]+$"), needs=["p.title"], erases="0 bits; a wire is nothing before and nothing after")
node("d.read", "liquidlight", "each of the 94 programs the game hands the device is read once and written as a braid, exact to thirty-two bits after the point", ["probe", "braid.reading"], B("read", r"^read: 94 of 94 programs of the game are written as braids, [0-9]+ instructions on [0-9]+ wires$"), needs=["d.braid"], erases="0 bits", measures="instructions and wires")
node("d.closed", "liquidlight", "every one of them is a law of a closed world: glean reads it, and makes its way back", ["glean.returns"], B("closed", r"^closed: 94 of 94 are laws of a closed world, read by glean 0\.[6-9]\.[0-9]+$"), needs=["d.read"], erases="0 bits")
node("d.hold", "liquidlight", "handed the same numbers, each hands on what a float machine makes of its source", ["ledger"], B("hold", r"^hold: 94 of 94 hold, ([0-9]+) of \1 numbers agree, the worst within [0-9.e-]+$"), needs=["d.closed"], erases="0 bits", measures="numbers laid beside a float machine's, and the worst of them")
node("d.back", "liquidlight", "run backwards, what each handed on is nothing again, and every borrowed wire was nothing again", ["braid.reading", "a14,a15,a22a"], B("back", r"^back: 94 of 94 come back to nothing, [0-9]+ wires looked at and 0 wrong$"), needs=["d.closed"], erases="0 bits", measures="wires looked at")
node("d.pace", "liquidlight", "how long one run of a braid takes on one lane", ["ledger"], B("pace", r"^pace: a vertex in [0-9]+ ns and a pixel in [0-9]+ ns in the middle, [0-9]+ ns at most, on one lane of .+$"), needs=["d.hold", "d.back"], measures="ns a vertex and ns a pixel on one lane, never added to the proof")
node("d.link", "liquidlight", "each of the 90 pairs the game links hands on, by name, exactly what the other is handed", ["probe"], B("link", r"^link: 90 of 90 pairs meet$"), needs=["d.read", "d.LinkProgram", "d.UseProgram"])
# the device in the protocol's own shape: what the game hands in is laid, every pixel is an observer, nothing is redone that has not changed
P = [
 ("in", "what the game hands in, its calls and their bytes, is laid in a ring as it comes and leaves when the frame has been seen", "laws", ["comes", "leaves"], ["glean.returns", "a19,c8.1"], ["BufferData", "BufferSubData", "TexImage2D", "TexSubImage2D", "DrawArrays", "DrawElements", "DrawElementsBaseVertex"], IN),
 ("vertex", "a draw's vertices are handed to its braid in the forms the game declared, and what it hands on is laid in registers that were nothing", "laws", ["turns"], ["braid.reading", "a14,a15,a22a"], ["read", "back", "in", "VertexAttribPointer", "VertexAttribIPointer", "BindVertexArray", "BindBuffer"], "0 bits; taken back by the same law run backwards"),
 ("nest", "what was handed on is laid in a nest: a triangle is at the address of every tile it touches, cut exactly at the edge of the view", "laws", ["nests"], ["glean.nest", "a23", "a24"], ["vertex", "Viewport", "PolygonMode"], "0 bits; taken back by the same law run backwards"),
 ("texel", "a texel is an address in a nest of levels: nearest or smooth, at the level the footprint asks for, kept once", "fns", ["texel"], ["glean.nest", "a23"], ["TexImage2D", "TexSubImage2D", "BindTexture", "ActiveTexture", "BindSampler", "SamplerParameteri", "SamplerParameterf", "TexParameteri"], "0 bits"),
 ("sight", "every pixel is an observer: on borrowed wires it meets the triangles at its address in their order, nearer hides farther and colour is laid over colour by the rules the game set, and what it sees is read once", "laws", ["sees"], ["glean.sight", "braid.reading", "a14,a15,a22a"], ["nest", "texel", "hold", "DepthFunc", "DepthMask", "BlendFuncSeparate", "ColorMask", "Enable", "Disable"], "0 bits inside; no pixel is written twice"),
 ("rest", "a tile whose address holds what it held keeps what it showed: nothing there is asked again", "laws", ["rests"], ["a0", "glean.sight"], ["sight"], "0 bits, and nothing out"),
 ("target", "a target the next pass reads pixel for pixel is seen through and never kept. one it reads with its neighbours is laid, read, and taken back", "laws", ["passes"], ["a14,a15,a22a", "a20"], ["sight", "BindFramebuffer", "FramebufferTexture2D", "GenFramebuffers", "Clear", "ClearColor", "ClearDepth", "DrawBuffer"], "0 bits"),
 ("blit", "what the pixels of the window saw goes to the window's frame: the only thing that leaves", "laws", ["shows"], ["a20"], ["target", "rest", "BlitFramebuffer"], OUT),
 ("fence", "a fence is passed at once: nothing in the device waits", "laws", ["fences"], ["a19,c8.1"], ["FenceSync", "ClientWaitSync", "DeleteSync"], "0 bits"),
]
for id, does, kind, names, by, needs, erases in P:
    node("d." + id, "liquidlight", does, by, {"seal": D, kind: names}, needs=["d." + n for n in needs], erases=erases)

# the screen
node("s.same", "screen", "the title screen through liquidlight is the title screen through the gpu", ["probe", "ledger"], says(["make", "-s", "screen.same"], r"^screen: the title differs from the gpu's in [0-9]+ of 2764800 pixels, within [0-9]+$"), needs=["w.device"], erases=OUT, measures="pixels that differ")
node("s.lanes", "screen", "pixels leave a band at a time, on any of the eight threads, and the picture is the same", ["a24"], says(["make", "-s", "screen.lanes"], r"^screen: 0 pixels differ on 1, 2, 4 and 8 lanes$"), needs=["s.same"], erases=OUT, measures="pixels that differ")
node("s.rest", "screen", "a frame that is the frame before asks for nothing", ["a0", "glean.sight"], says(["make", "-s", "screen.rest"], r"^screen: at rest 0 pixels are asked for$"), needs=["s.same"], erases="0 bits, and no frame out", measures="pixels asked at rest")
node("s.full", "screen", "the whole screen at its top rate: 2560 by 1080, 75 a second", ["ledger"], says(["make", "-s", "screen.full"], r"^screen: [0-9.]+ ms a frame at 2560x1080 on 8 lanes, within 13\.33$"), needs=["s.lanes", "s.rest"], erases=OUT, measures="ms a frame on this laptop, beside the gpu's own ms for the same frame")

# the boundary
node("e.module", "boundary", "the library takes in the system's three own libraries and nothing else, and gives out only names the bindings look up", ["a19,c8.1"], says(["python3", "tools/module.py"], r"^module: [0-9]+ bytes, takes [1-3] libraries, gives [0-9]+ names, all of them asked for$"), needs=["w.run", "d.world"], erases="what crosses here is all that is ever erased", measures="bytes of library")
node("e.fixed", "boundary", "its bytes are fixed: a title screen, a world, an hour on a server, the same bytes", ["a19,c8.1", "softerspace"], says(["make", "-s", "boundary.fixed"], r"^boundary: [0-9]+ bytes at the title and after an hour, returned to the byte$"), needs=["s.same"], measures="bytes")
node("e.return", "boundary", "a frame drawn and taken back leaves every register as it was", ["glean.returns", "a14,a15,a22a"], says(["make", "-s", "boundary.return"], r"^boundary: [0-9]+ frames out and back, returned to the byte$"), needs=["d.target"], measures="frames out and back")
node("e.system", "boundary", "nothing is put into the system: no driver is signed or loaded, secure boot stays on, no service is made", ["ledger"], {"absent": r"bcdedit|testsigning|CreateService|\.sys\b|sc\.exe", "in": ["launcher/*", "native/*", "law/*"]}, needs=["e.module"], erases="nothing")

# the launcher
L = [
 ("same", "the game it starts is the one the other launcher starts: 1.21.11 on fabric loader 0.20.1, the same java, the same jars and assets", says(["python3", "tools/trace.py", "layout"], r"^layout: fabric-loader-0\.20\.1-1\.21\.11, java 21, 84 jars, assets 29$"), ["p.title"]),
 ("signin", "sign-in is the official one, in the player's own browser. the launcher never sees a password", says(["python3", "tools/launch.py", "signin"], r"^signin: the official flow, and no password field anywhere in the launcher$"), ["same"]),
 ("owns", "the game starts only for an account that owns it", says(["python3", "tools/launch.py", "owns"], r"^owns: refused without the entitlement, started with it$"), ["signin"]),
 ("files", "every file it starts is the official one, checked against the digest in the official list", says(["python3", "tools/launch.py", "files"], r"^files: [0-9]+ of [0-9]+ as the official list has them$"), ["same"]),
 ("start", "it names the frost library for the window and for the device, and starts the game", says(["python3", "tools/launch.py", "start"], r"^start: the game is up on softpoint and liquidlight$"), ["owns", "files", "e.module", "s.full"]),
 ("screen", "while the game is up the screen runs at its top rate, and is put back as it was after", says(["python3", "tools/launch.py", "screen"], r"^screen: 75 while it runs, as before after$"), ["start"]),
 ("quit", "closing it leaves nothing behind: no task, no changed setting, no file outside its folder", says(["python3", "tools/launch.py", "quit"], r"^quit: nothing left behind$"), ["start", "e.system"]),
]
for id, does, gate, needs in L:
    node("l." + id, "launcher", does, ["probe", "ledger"], gate, needs=[n if "." in n else "l." + n for n in needs], erases="nothing", measures="what the launcher did")

# the engine: the game's own bytecode, written as braids until no java machine runs
T["pbit.bank"] = "n petabit banks are addressed from one slab of fixed size, with sparse writes, undo records and a seal (pbit)"
T["java"] = "measured against the java machine itself: the same method, handed the same numbers, on the same laptop (trace/engine.json)"
EN = lambda word, pattern: says(["python3", "tools/engine.py", word], pattern)
J = [
 ("fetch", "frost asks the game's keepers for the game: its client, the names they publish for it, every library and the loader's, each held against the name of its bytes", ["probe"],
  says(["python3", "tools/fetch.py", "1.21.11", "0.20.1"], r"^fetch: 1\.21\.11 with fabric 0\.20\.1: ([0-9]+) files, [0-9]+ bytes, \1 of \1 held against the name of their bytes, java 21, asset index 29$"), ["l.same"], "nothing", "files and bytes"),
 ("census", "the engine as it is shipped, counted: every class, method and instruction of the game and of its libraries, and the kinds of word each method uses", ["java"],
  EN("census", r"^census: the game is [0-9]+ classes, [0-9]+ methods and [0-9]+ instructions; its libraries are [0-9]+ classes, [0-9]+ methods and [0-9]+ instructions$"), ["fetch"], "nothing", "classes, methods, instructions"),
 ("numbers", "a method that takes numbers and hands back a number is written as a braid: each number it makes a wire, a choice both ways with the one taken read at the end, a loop laid out turn by turn, a call laid in where it is made, down into java's own library", ["braid.reading", "glean.returns"],
  EN("read", r"^read: [1-9][0-9]* of [0-9]+ methods of the engine are written as braids, [0-9]+ instructions on [0-9]+ wires, in ([0-9]+) of \1 closed worlds read by glean 0\.[7-9]\.[0-9]+$"), ["census", "d.braid"], "0 bits", "methods, instructions, wires"),
 ("hold", "each braid is handed thirty-two sets of numbers, the ends and the odd ones first, and says what the java machine says to the last bit. where java stops with an error, a wire says it fell", ["java", "braid.reading"],
  EN("hold", r"^hold: ([0-9]+) of \1 hold, ([0-9]+) of \2 numbers the same as the java machine's to the last bit, 0 parted$"), ["numbers"], "0 bits", "numbers the same"),
 ("back", "run backwards, what each braid handed back is nothing again, and every borrowed wire was nothing again", ["braid.reading", "a14,a15,a22a"],
  EN("back", r"^back: ([0-9]+) of \1 come back to nothing, [0-9]+ wires looked at and 0 wrong$"), ["hold"], "0 bits", "wires looked at"),
 ("things", "a method reads and writes the things it is handed: a thing is its numbers laid in a pbit bank, a field read is a braid from its place, a field written is handed on at the end, and a new thing is laid on wires", ["pbit.bank", "braid.reading", "a14,a15,a22a"],
  EN("things", r"^things: ([0-9]+) of \1 hold, ([0-9]+) of \2 numbers the same as the java machine's to the last bit, 0 parted$"), ["back"], "what a written field replaces leaves at the boundary", "methods, fields read and written"),
 ("rows", "a row of numbers is a stretch of the bank: its length lies before it, and a read is a braid from the place its index names", ["pbit.bank", "braid.reading"],
  EN("rows", r"^rows: ([0-9]+) of \1 hold, ([0-9]+) of \2 numbers the same as the java machine's to the last bit, 0 parted$"), ["things"], "0 bits", "methods"),
 ("kinds", "a call on a thing that may be one of many kinds is each kind's braid, under the kind the thing names", ["glean.returns", "braid.reading"],
  EN("kinds", r"^kinds: ([0-9]+) of \1 hold, ([0-9]+) of \2 numbers the same as the java machine's to the last bit, 0 parted$"), ["things"], "0 bits", "methods, kinds at a call"),
 ("turns", "a loop whose end is known only as it runs is a ladder: each turn a rung on borrowed wires, climbed down again on the way back", ["a14,a15,a22a", "glean.returns"],
  EN("turns", r"^turns: ([0-9]+) of \1 hold, ([0-9]+) of \2 numbers the same as the java machine's to the last bit, 0 parted$"), ["rows"], "0 bits", "methods, rungs"),
 ("falls", "an error caught is a choice like any other: the wire that says a method fell is read where the catch stands", ["braid.reading"],
  EN("falls", r"^falls: ([0-9]+) of \1 hold, ([0-9]+) of \2 numbers the same as the java machine's to the last bit, 0 parted$"), ["kinds"], "0 bits", "methods"),
 ("closures", "a function handed on as a thing is a thing like any other: what it holds, and the braid it names", ["braid.reading"],
  EN("closures", r"^closures: ([0-9]+) of \1 hold, ([0-9]+) of \2 numbers the same as the java machine's to the last bit, 0 parted$"), ["kinds"], "0 bits", "methods"),
 ("strings", "text is a row of numbers, and java's own library for it is braids like the rest", ["braid.reading"],
  EN("strings", r"^strings: ([0-9]+) of \1 hold, ([0-9]+) of \2 numbers the same as the java machine's to the last bit, 0 parted$"), ["rows", "kinds"], "0 bits", "methods"),
 ("curves", "sine, cosine, powers and logarithms come from java's own library, read from its bytecode and written as braids", ["braid.reading"],
  EN("curves", r"^curves: ([0-9]+) of \1 hold, ([0-9]+) of \2 numbers the same as the java machine's to the last bit, 0 parted$"), ["rows", "turns"], "0 bits", "methods"),
 ("out", "every call the engine makes out of itself is the boundary and nothing else: the window and touch to softpoint, the screen to liquidlight, files, sockets, sound and the clock to softshell", ["probe", "ledger"],
  EN("out", r"^out: ([0-9]+) of \1 calls out of the engine are answered at the boundary$"), ["census", "w.run"], IN, "calls out"),
 ("wake", "the game wakes itself in softspace: its classes' first steps and its registries are braids, and what they make is the bank the engine starts from", ["pbit.bank", "qbit.state"],
  EN("wake", r"^wake: the bank after waking is the java machine's, [0-9]+ things and [0-9]+ numbers the same$"), ["strings", "closures", "falls", "turns"], "0 bits", "things and numbers the same"),
 ("threads", "the game's threads are laws of one closed world taking turns, so a lock is a turn and never a wait", ["glean.nest", "softerspace"],
  EN("threads", r"^threads: [0-9]+ threads take turns in one closed world$"), ["wake"], "0 bits", "threads"),
 ("tick", "one tick of the game is one law: it reads the bank, the work between is braids on borrowed wires, and what it writes is handed on once at the boundary", ["a14,a15,a22a", "pbit.bank", "softerspace"],
  EN("tick", r"^tick: ([0-9]+) of \1 ticks leave the bank the java machine leaves$"), ["wake", "threads", "out"], "what a tick replaces leaves at the boundary, whatever the work inside", "ticks the same"),
 ("pace", "ticks and frames measured beside the java machine on the same laptop, each in its own column", ["java", "ledger"],
  EN("pace", r"^pace: [0-9.]+ ms a tick here and [0-9.]+ ms on the java machine, on the same laptop$"), ["tick"], "nothing", "ms a tick"),
]
for id, does, by, gate, needs, erases, measures in J:
    node("j." + id, "machine", does, by, gate, needs=[n if "." in n else "j." + n for n in needs], erases=erases, measures=measures)
node("j.machine", "machine", "the engine entire in softspace: every method the game reaches from its start is a braid, its things lie in pbit banks, and no java machine runs", ["softerspace", "glean.nest", "qbit.state", "pbit.bank"],
     EN("whole", r"^whole: every method reached from the game's start is a braid, [0-9]+ of them, and the game is up with no java machine$"), needs=["j.tick", "j.pace", "l.start"], erases="0 bits at every depth")

G = {"schema": "glean.graph.v1", "name": "a launcher that is the driver",
     "says": "the same game the other launcher starts, bought and signed in to as always, with one difference: what it takes for its hardware is frost. softpoint stands where the window library stood and liquidlight where the gpu driver stood, each a closed world written in glean. the nodes below are not chosen by hand: the first of them measure the game itself, and every call it was seen to make is a node. erasure is proved and stays at the boundary. rates are measured on this laptop and stand in their own column, beside the gpu's own. no node says that it is done.",
     "theorems": T, "nodes": N}
G["name"] = "frost: a launcher that is the engine's compiler and its driver"
G["says"] += " frost goes further than standing where the hardware stood: it reads the engine itself from its bytecode and writes it as braids, method by method, each held against the java machine to the last bit, until no java machine runs."
json.dump(G, open(root / 'graph.json', 'w'), indent=1, ensure_ascii=False)
print(len(N), 'nodes')
