"""Run every variant, save results to results/*.json.  python3 experiments.py [group]"""
import json
import os
import sys

from analyze import summarize, card_power
from dac import make_cfg

VARIANTS = {
    # ---- the rules as written, and the different readings of ambiguous text
    "baseline": {},
    "seal +2 (not x2)": dict(seal_mode="plus2"),
    "blockbuster accumulates each turn": dict(blockbuster_mode="accumulate"),
    "installation: different sets ok": dict(inst_rule="set"),
    # ---- action-card fixes
    "Artist's Call: one player only": dict(call_scope="one_player"),
    "Artist's Call: must already own that set": dict(call_scope="must_own"),
    "Artist's Call removed (+3 Nu-uh)": dict(actions={"Artist's Call": 0, "Nu-uh!": 7}),
    "Fire: opponents only": dict(fire_scope="opponents"),
    "Fire: hits the leader only": dict(fire_scope="one_player"),
    "Riot: discard 2 instead of skip": dict(riot_mode="discard2"),
    "Riot: skip draw only": dict(riot_mode="skip_draw"),
    "Merger can move sculpture": dict(merger_no_sculpture=False),
    "more Nu-uh (6)": dict(actions={"Nu-uh!": 6, "Permit": 2}),
    "Blockbuster x3, Permit x3": dict(actions={"Blockbuster Show": 3, "Permit": 3}),
    # ---- turn structure
    "play 3 per turn": dict(plays=3),
    "start with 5 cards": dict(hand_start=5),
    "hand limit 5": dict(hand_limit=5),
    "catch-up draw for last place": dict(catchup_draw=True),
    # ---- win condition
    "win 18 pts + 2 sets": dict(win_points=18),
    "win 25 pts + 2 sets": dict(win_points=25),
    "win 21 pts + 3 sets": dict(win_sets=3),
    "win 30 pts + 3 sets": dict(win_points=30, win_sets=3),
    # ---- vertical vs horizontal growth
    "VERTICAL ONLY: loose cards score 0": dict(loose_cards_score=False),
    "HORIZONTAL row scales (2:+4, 3:+9)": dict(two_kind_mode="scaling"),
    "HORIZONTAL exhibition (1 set per category +5)": dict(exhibition_bonus=5),
    "HORIZONTAL sprawl penalty -1 per open column": dict(sprawl_penalty=1),
    "HORIZONTAL row +2 per extra set": dict(row_bonus_per_extra=2),
}

ROUND2 = {
    "first player draws 1 on turn 1": dict(first_turn_draw=1),
    "first player draws 0 on turn 1": dict(first_turn_draw=0),
    "first player plays 1 on turn 1": dict(first_turn_plays=1),
    "later seats +1 starting card": dict(later_seat_extra=1),
    "HORIZONTAL wing +1 per set beyond 2 in row": dict(wing_bonus=1),
    "HORIZONTAL wing +2 per set beyond 2 in row": dict(wing_bonus=2),
    "HORIZONTAL survey row (1 of every set in category) +4": dict(survey_bonus=4),
    "HORIZONTAL survey row counts as a collection": dict(survey_counts_as_set=True),
    "HOLD tension: debut +2": dict(debut_bonus=2),
    "HOLD tension: debut +3": dict(debut_bonus=3),
}
VARIANTS.update(ROUND2)


def go(names, players=2, n=2000, tag=""):
    os.makedirs("results", exist_ok=True)
    for name in names:
        cfg = make_cfg(**VARIANTS[name]) if isinstance(VARIANTS.get(name), dict) else name
        m = summarize(cfg, n=n, players=players)
        safe = f"{tag}{name}".replace(" ", "_").replace(":", "").replace("'", "").replace("/", "-")
        path = f"results/{safe}.json"
        with open(path, "w") as f:
            json.dump(m, f, indent=1)
        sc = m["scorecard"]
        print(f"{name:48s} overall {sc['OVERALL']:5}  first {m['first_wr']}  rounds {m['rounds_mean']}  "
              f"skill {m.get('smart_vs_random')}  comeback {m['comeback']}  personas {m.get('persona_wr')}", flush=True)


MULTI = ["baseline", "first player draws 1 on turn 1", "Artist's Call: one player only",
         "Artist's Call: must already own that set", "Fire: opponents only", "Fire: hits the leader only",
         "Riot: skip draw only", "win 25 pts + 2 sets", "HORIZONTAL wing +1 per set beyond 2 in row"]


def multi():
    for np_ in (3, 4):
        print(f"--- {np_} players", flush=True)
        go(MULTI, players=np_, n=1500, tag=f"{np_}p_")


FIX = dict(first_turn_draw=1)
ROUND4 = {
    "R4 fix1 only (first player draws 1)": dict(FIX),
    "R4 loose cards worth 1 flat": dict(FIX, loose_mode="flat1"),
    "R4 loose cards worth half": dict(FIX, loose_mode="half"),
    "R4 completion bonus +3": dict(FIX, complete_bonus=3),
    "R4 loose 1 flat + completion +3": dict(FIX, loose_mode="flat1", complete_bonus=3),
    "R4 loose half + completion +3": dict(FIX, loose_mode="half", complete_bonus=3),
    "R4 installation not a collection": dict(FIX, inst_counts_as_set=False),
    "R4 loose 1 flat + completion +3 + inst not a collection": dict(FIX, loose_mode="flat1", complete_bonus=3,
                                                                   inst_counts_as_set=False),
    "R4 loose 1 flat + completion +3 + win 25": dict(FIX, loose_mode="flat1", complete_bonus=3, win_points=25),
}
VARIANTS.update(ROUND4)

B = dict(FIX, complete_bonus=3)
ROUND5 = {
    "R5 base (+3 completion, first draws 1)": dict(B),
    "R5 Call: one gallery": dict(B, call_scope="one_player"),
    "R5 Call: one gallery, must own the set": dict(B, call_scope="must_own_one"),
    "R5 Fire: opponents only": dict(B, fire_scope="opponents"),
    "R5 Fire: one chosen player loses 2": dict(B, fire_scope="one_player", fire_cards=2),
    "R5 Blockbuster +2 flat": dict(B, bb_flat=2),
    "R5 combo: Call one gallery + Fire opp + BB+2": dict(B, call_scope="one_player", fire_scope="opponents", bb_flat=2),
    "R5 combo + Call must own": dict(B, call_scope="must_own_one", fire_scope="opponents", bb_flat=2),
}
VARIANTS.update(ROUND5)


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    np_ = int(sys.argv[2]) if len(sys.argv) > 2 else 2
    groups = {"r2": ROUND2, "r4": ROUND4, "r5": ROUND5}
    names = list(groups.get(which, VARIANTS))
    go(names, players=np_, n=2000 if np_ == 2 else 1500, tag="" if np_ == 2 else f"{np_}p_")
