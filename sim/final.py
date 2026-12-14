"""Final comparison: rules as written vs recommended rules, 2/3/4 players.  python3 final.py"""
import json
from analyze import summarize, card_power, scorecard
from dac import make_cfg

RULES_AS_WRITTEN = {}
RECOMMENDED = dict(
    first_turn_draw=1,          # first player draws 1 (not 2) on their very first turn
    complete_bonus=3,           # completing a collection: +3 (was +1)
    call_scope="one_player",    # Artist's Call: take one set from ONE gallery
    fire_scope="opponents",     # Fire at the Warehouse: every OTHER player discards 1
    bb_flat=2,                  # Blockbuster Show: +2, plus +1 per completed collection
)

if __name__ == "__main__":
    out = {}
    for label, ov in (("rules as written", RULES_AS_WRITTEN), ("recommended", RECOMMENDED)):
        cfg = make_cfg(**ov)
        b, pw = card_power(cfg, n=2000)
        for np_ in (2, 3, 4):
            m = summarize(cfg, n=3000 if np_ == 2 else 1500, players=np_)
            if np_ == 2:
                m["card_power"] = pw
                m["scorecard"] = scorecard(m, cfg, np_)
            out[f"{label} | {np_}p"] = m
            print(f"{label} {np_}p overall {m['scorecard']['OVERALL']}", m["scorecard"], flush=True)
    with open("results/final.json", "w") as f:
        json.dump(out, f, indent=1)
