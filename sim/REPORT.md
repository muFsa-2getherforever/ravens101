# Dearest Art Collector: simulation report

About 150,000 simulated games covering 60+ rule variants at 2, 3 and 4 players.
The art cards come from the final print files. The rules come from the rulebook pages.

## How to read this

A simulation can't measure fun directly. What it can measure are the things that make a
strategy game feel good. Each one is scored 1–10 against a target band (`analyze.py → scorecard`):

| Attribute | What's measured | Target |
|---|---|---|
| Fairness | Win rate by seat | Within ±2.5% of even |
| Pace | Rounds per game | 7–12 |
| Skill rewarded | Strategic AI vs random AI | Strategic wins 75–92% |
| Many paths to win | 4 AI styles: Smart, Builder (never attacks), Raider (attacks a lot), Hoarder (holds cards) | Spread ≤ 12% |
| Comebacks, but leading matters | How often the mid-game leader does *not* win | 25–42% (2p) |
| Close finishes | Loser reaches 70% of the winning target | 50–85% |
| Interaction | Attacks per player per round | 0.25–0.6 |
| Every card matters | No card dead in hand; none swings a game by >6% | — |
| Decisive | Games that stall | <1% |
| Meaningful choices | Legal options per decision | 6–25 |

The AI players look one move ahead. They are decent but not human: they don't bluff or
make deals, and they can't plan two turns ahead.

## Results

| | 2 players | 3 players | 4 players |
|---|---|---|---|
| **Rules as written** | **9.3** | 9.0 | 8.9 |
| **Recommended rules** | **9.8** | 9.3 | 9.4 |

2-player games reach 10/10 on 9 of the 10 attributes. Close finishes scores 8.9 because
89% of games are close, just above the 85% band; that's tension, not a flaw.
3–4 player games still miss on one attribute (see Flaw 5).

## What works, keep it

* **The core loop.** Draw 2, play 2, gallery on the table, hand stays safe. Games take 11
  rounds at 2 players and 7–9 at 4, with 8–12 real choices every decision and no stalls.
  Skill clearly matters (the strategic AI beats random 93–94%) but doesn't guarantee a win.
* **Nu-uh!** It's used 2–5 times a game and is the counterplay that makes attacks feel fair.
* **Corporate Merger, Board Review, Start a Riot, Permit and Installation** are all
  healthy: they're played often, and none is overpowered.
* **The sculpture exemption on Corporate Merger.** Letting Merger move sculpture made
  the game worse (9.15 → 8.87).
* **Seal x2 vs Seal +2, and Blockbuster per-turn vs static.** In simulation these made
  no difference, so pick whichever wording is clearer. The rulebook currently says both
  (see Ambiguities).
* **Two of a Kind.** This is already your sideways-growth rule, and it works. About a
  quarter of winners use it.

## Flaws, worst first

1. **The first player wins 55–56% of 2-player games.**
   Fix: the first player draws **1** card (not 2) on their first turn. Result: 51–52%.
   (Drawing 0 overcorrects to 48%. Limiting their first turn to 1 play also works, 51.6%.)

2. **You win by dumping cards on the table, not by collecting.** In the rules as written,
   45% of the winner's points come from cards in *unfinished* columns. Finishing a
   collection only adds +1, and 21 points comes almost for free: only ~10% of 2-player
   wins are actually decided by the points requirement. The game is really a race to
   finish 2 collections.
   Fix: completing a collection is worth **+3**. That gives the best score of every
   scoring variant tried (9.4 vs 9.2). Removing loose-card points entirely ("vertical
   only") made games long and dull (8.1).

3. **Artist's Call is a game-decider at 3–4 players.** Taking a set from *every* gallery
   is huge. At 4 players, someone who never plays it wins only 4% of games.
   Fix: take every card of one set from **one** gallery. For 3–4 players, also require
   that you already own a card of that set (tested: 8.71 → 8.92 at 4 players).

4. **Two dead cards.**
   * **Fire at the Warehouse** gets played only 11–17% of the times it's in hand, because
     it burns your own art too. Fix: **every *other* player** discards one artwork.
     Use rate goes 17% → 52%.
   * **Blockbuster Show** gets played only 9–24% of the time, because the game ends at 2
     collections, before it pays off. Fix: **+2 points, plus +1 per completed
     collection**. Use rate goes 24% → 72%.

5. **Not yet fixed: at 4 players, being ahead barely matters.** The player leading at the
   table (most collections, then most points) three-quarters of the way through wins
   only 34–37% of 4-player games; pure chance would be 25%. At 2 players it's 61–64%,
   which is the healthy range.
   Things that didn't fix it: capping attacks at 1 per turn, removing Start a Riot, more
   Nu-uh cards, a face-up "Auction House" display to draw from, raising the points
   target, and requiring 3 collections (which made games drag to 17 rounds).
   With all attacks removed, the leader wins 57% but games take 17 rounds. So the chaos
   comes from three opponents attacking you between each of your turns.
   Monopoly Deal has the same thing. Either accept that 4 players is a chaotic party
   mode, or keep looking (see "Still open").

6. **The hold-or-commit tension (a pilot question) is weak.** The AI that holds cards in
   hand loses more than the others in every version (42–45%). Committing cards to your
   gallery is nearly always right. A "debut" bonus (+2 or +3 for finishing a collection
   with 2 cards played the same turn) made no measurable difference. That may be a limit
   of the AI, which can't plan a turn ahead, so playtest it with people.

## Growing sideways vs stacking up

Sideways ideas tested on top of the vertical columns:

| Idea | Effect |
|---|---|
| Two of a Kind (current rule) | Healthy. About 25% of winners use it |
| Bonus for a 3rd/4th collection in a category | **No effect.** Games end at 2 collections, so it never triggers |
| Exhibition bonus (one collection in each category) | **No effect**, same reason |
| Wing: +1 or +2 for each set started beyond 2 in a category | Slightly worse (9.06–9.08 vs 9.15). Rewards spreading thin |
| Survey row (one card of every set in a category) +4 | Neutral to slightly worse (9.11) |
| Survey row counts as a collection | **Worse** (8.82). Games too short; first player wins 59% |
| Penalty of −1 per unfinished column | Neutral (9.12). Makes holding cards weaker still |

**Verdict:** keep collections growing vertically. Sideways rewards only matter if games
last long enough to reach them, and the 2-collection win cuts that off. If you want
sideways growth in the game, Two of a Kind already does the job. Lay out completed
collections side by side by category so players can see it.

## How players actually win (recommended rules, 2 players)

Winning score is 36 on average. Every winner has exactly 2 finished collections.

* Cards in unfinished columns: 37%
* Cards in finished collections: 20%
* Completion bonuses (+3 per collection, +3 per Installation): 17%
* Artist's Seal: 12%
* Two of a Kind and Blockbuster Show: 10%
* Permit: 4%

62% of winners finish an Installation. It's the fastest second collection, since it only
needs the Installation card plus 2 marked artworks. At 4 players that drops to 37%.

**The three winning routes are:**

1. Build two normal sets (finished sets now score more with +3).
2. One set plus an Installation shortcut.
3. Steal your way to completion with Artist's Call.

Seal protects your lead, and the bigger a collection is when you seal it, the more it pays.

## Recommended rule changes

1. The first player draws 1 card on their first turn.
2. Completing a collection = **+3** (Installations stay +3).
3. **Artist's Call:** take every card of one set from **one** gallery. At 3–4 players you
   must already own a card of that set.
4. **Fire at the Warehouse:** every *other* player discards one artwork from their gallery.
5. **Blockbuster Show:** +2 points, plus +1 for each completed collection you own.

## Ambiguities in the rulebook

* **Artist's Seal:** the card says "2+ points"; the scoring page says "2x the collection".
* **Blockbuster Show:** "+1 for every completed collection, at the end of every turn". Is
  that a running total that grows each turn, or a fixed bonus? Both play the same, but
  players will ask.
* **Installation:** "Two of the same category do not count". The simulation reads this as
  the 2 marked artworks having to be from different categories.
* **Board Review:** where does a stolen Seal go if you have no completed collection?
* **Action card counts:** the files only had the art cards, so the counts of each action
  card are **assumed** (see `dac.py → BASE["actions"]`). Please confirm them.

## Still open

* 4-player chaos (Flaw 5). Ideas not yet tried: a "protected collection" on your first
  completed set; attacks only allowed against the player with the most points or
  collections; a short-game version for 4 players.
* Playtest the hold-or-commit question with humans.

## Running it yourself

```
python3 analyze.py        # the rules as written
python3 experiments.py    # all single-change variants
python3 final.py          # rules as written vs recommended, 2/3/4 players
python3 winpaths.py       # where the winner's points come from
```

Every rule is a setting in `dac.py → BASE`.
