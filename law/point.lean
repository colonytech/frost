import glean.speak
open glean

/-! softpoint at a desk. the window of a game, its keys, its pointer and its clock are one closed world. what the machine has
to say comes in at the boundary as touch records, and each is laid in a ring in the order it came. the game is handed them in
that order, and a record that has been handed over leaves the ring by the numbers it came with. everything else the game
sets, a hint, a mode, where it wants its records, is a register taken from what it was to what it is. nothing is overwritten. -/

world point closed where
  registers
    ring[r < 1024, f < 6] : i64     -- the records that wait: what kind, four numbers, and the date
    laid[k < 1]           : i64     -- how many have come in
    gone[k < 1]           : i64     -- how many the game has been handed
    key[k < 512]          : i64     -- every key: 0 up, 1 down
    button[k < 8]         : i64
    place[k < 4]          : i64     -- the pointer's x and y, and the wheel's two sums
    pane[k < 64]          : i64     -- the window: its size and place, its modes, the hints it was made with
    hook[k < 32]          : i64     -- where the game wants each kind of record
    told[k < 8]           : i64     -- frames shown, times the game looked, records that found the ring full

/-- a record comes in and is laid at the end of the ring -/
law touches(kind, a, b, c, d, t) of point {
  laid[0] += 1
  let r = (laid[0] - 1) & 1023
  ring[r, 0] += kind  ring[r, 1] += a  ring[r, 2] += b  ring[r, 3] += c  ring[r, 4] += d  ring[r, 5] += t
}
/-- the game has been handed the oldest record, and it leaves by the numbers it came with -/
law leaves(kind, a, b, c, d, t) of point {
  gone[0] += 1
  let r = (gone[0] - 1) & 1023
  ring[r, 0] -= kind  ring[r, 1] -= a  ring[r, 2] -= b  ring[r, 3] -= c  ring[r, 4] -= d  ring[r, 5] -= t
}
/-- a key goes from what it was to what it is -/
law presses(k, was, now) of point { key[k] += now - was }
/-- and a button -/
law clicks(b, was, now) of point { button[b] += now - was }
/-- the pointer moves, or the wheel turns -/
law moves(f, much) of point { place[f] += much }
/-- the window, or a mode of it, goes from what it was to what it is -/
law sets(f, was, now) of point { pane[f] += now - was }
/-- the game says where it wants a kind of record -/
law hooks(f, was, now) of point { hook[f] += now - was }
/-- a frame is shown, or the game looks for records -/
law tells(f, much) of point { told[f] += much }
def main : IO Unit := speak "" point [touches.c, leaves.c, presses.c, clicks.c, moves.c, sets.c, hooks.c, tells.c]
