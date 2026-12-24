import glean.speak
open glean

/-! the launcher's own world. where it stands, what it has asked the outside for and what has come, and how it is set: each a
register taken from what it was to what it is. everything else the launcher does is the boundary itself: asking the game's
keepers for its files, asking the player's keeper who the player is, and starting the game -/

world frost closed where
  registers
    stage[k < 1] : i64        -- where it stands
    asked[f < 2] : i64        -- files and bytes asked of the outside
    come[f < 2] : i64         -- files and bytes that have come
    set[k < 16] : i64         -- how it is set: memory, the whole screen, who is signed in

/-- it moves from one stage to the next -/
law moves(was, now) of frost { stage[0] += now - was }
/-- something is asked of the outside -/
law asks(files, bytes) of frost { asked[0] += files  asked[1] += bytes }
/-- something has come -/
law comes(files, bytes) of frost { come[0] += files  come[1] += bytes }
/-- a setting is taken from what it was to what it is -/
law sets(f, was, now) of frost { set[f] += now - was }
def main : IO Unit := speak "" frost [moves.c, asks.c, comes.c, sets.c]
