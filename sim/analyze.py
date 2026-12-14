"""Metrics + 1-10 scorecard for a rules config.  python3 analyze.py"""
import random
import statistics as st
from collections import defaultdict
from multiprocessing import Pool

from dac import Game, make_bot, make_cfg

ACTIONS = ["Artist's Call", "Fire at the Warehouse", "Corporate Merger", "Board Review", "Start a Riot",
           "Permit", "Artist's Seal", "Blockbuster Show", "Installation", "Nu-uh!"]


def _run(args):
    cfg, seats, n, seed = args
    out = []
    for i in range(n):
        rng = random.Random(seed * 100003 + i)
        g = Game(cfg, [make_bot(s, rng) for s in seats], rng).play()
        played = defaultdict(lambda: defaultdict(int))
        blocked = defaultdict(int)
        for pi, a, ok in g.plays:
            played[pi][a] += 1
            if not ok:
                blocked[a] += 1
        mid = len(g.leader_by_round) // 2
        mid_leader = g.leader_by_round[mid - 1] if mid >= 1 else None
        changes = 0
        prev = None
        for ld in g.leader_by_round:
            if len(ld) == 1:
                if prev is not None and ld[0] != prev:
                    changes += 1
                prev = ld[0]
        out.append(dict(
            winner=g.winner, ended=g.ended_by, rounds=g.round,
            scores=[g.score(p) for p in g.players], sets=[len(g.completed(p)) for p in g.players],
            played={k: dict(v) for k, v in played.items()}, blocked=dict(blocked),
            mid_leader=mid_leader, lead_changes=changes, log=dict(g.log),
            win_breakdown=g.breakdown(g.players[g.winner]),
            win_turn_scores=g.score_by_round,
            prog=g.prog_by_round,
        ))
    return out


def run(cfg, seats, n=2000, seed=1, rotate=True):
    """Play n games; if rotate, seats are cycled so every persona sits everywhere."""
    jobs = []
    k = len(seats)
    per = max(1, n // (8 * (k if rotate else 1)))
    chunks = []
    rots = range(k) if rotate else [0]
    for r in rots:
        order = seats[r:] + seats[:r]
        m = n // len(rots)
        for c in range(0, m, per):
            jobs.append((cfg, order, min(per, m - c), seed + 7919 * r + c))
            chunks.append(order)
    with Pool(4) as pool:
        res = pool.map(_run, jobs)
    games = []
    for order, rs in zip(chunks, res):
        for g in rs:
            g["seats"] = order
            games.append(g)
    return games


def summarize(cfg, n=2000, seed=1, players=2, quick=False):
    m = {}
    mirror = run(cfg, ["Smart"] * players, n, seed, rotate=False)
    wins = defaultdict(int)
    for g in mirror:
        wins[g["winner"]] += 1
    m["seat_wr"] = [round(wins[i] / len(mirror), 3) for i in range(players)]
    m["first_wr"] = m["seat_wr"][0]
    rounds = [g["rounds"] for g in mirror]
    m["rounds_mean"] = round(st.mean(rounds), 1)
    m["rounds_p10_p90"] = (sorted(rounds)[len(rounds) // 10], sorted(rounds)[9 * len(rounds) // 10])
    m["timeout"] = round(sum(g["ended"] == "timeout" for g in mirror) / len(mirror), 3)
    cb = [g for g in mirror if g["mid_leader"] and len(g["mid_leader"]) == 1]
    m["comeback"] = round(sum(g["winner"] != g["mid_leader"][0] for g in cb) / max(1, len(cb)), 3)
    late = [g for g in mirror if len(g["win_turn_scores"]) >= 4]
    lw = 0
    for g in late:
        sc = g["win_turn_scores"][int(len(g["win_turn_scores"]) * 0.75) - 1]
        lw += g["winner"] == sc.index(max(sc))
    m["late_leader_wins"] = round(lw / max(1, len(late)), 3)
    # leader as a player at the table would read it: most finished collections, then points
    def lead_wins(frac):
        ok = tot = 0
        for g in mirror:
            pr = g["prog"]
            if len(pr) < 3:
                continue
            row = pr[max(0, int(len(pr) * frac) - 1)]
            best = max(row)
            if row.count(best) > 1:
                continue
            tot += 1; ok += g["winner"] == row.index(best)
        return round(ok / max(1, tot), 3)
    m["table_leader_wins_mid"] = lead_wins(0.5)
    m["table_leader_wins_late"] = lead_wins(0.75)
    m["lead_changes"] = round(st.mean(g["lead_changes"] for g in mirror), 2)
    losers = []
    for g in mirror:
        for i, s in enumerate(g["scores"]):
            if i != g["winner"]:
                losers.append(s)
    m["close_games"] = round(sum(s >= 0.7 * cfg["win_points"] for s in losers) / len(losers), 3)
    m["win_score_mean"] = round(st.mean(g["scores"][g["winner"]] for g in mirror), 1)
    tot_dec = sum(g["log"].get("decisions", 0) for g in mirror)
    m["options_per_decision"] = round(sum(g["log"].get("options", 0) for g in mirror) / max(1, tot_dec), 1)
    m["pass_rate"] = round(sum(g["log"].get("passes", 0) for g in mirror) / max(1, tot_dec), 3)
    att = sum(sum(v for a, v in pl.items() if a in ("Artist's Call", "Fire at the Warehouse", "Corporate Merger",
                                                        "Board Review", "Start a Riot"))
              for g in mirror for pl in g["played"].values())
    m["attacks_per_player_round"] = round(att / sum(g["rounds"] * players for g in mirror), 2)
    m["nuuh_per_game"] = round(sum(g["log"].get("nuuh", 0) for g in mirror) / len(mirror), 2)
    # card health: win rate of a player who played >=1 of the card vs who did not
    cards = {}
    for a in ACTIONS:
        if a not in cfg["actions"] or a == "Nu-uh!":
            continue
        w_p = n_p = w_n = n_n = 0
        total = 0
        for g in mirror:
            for i in range(players):
                k = g["played"].get(i, {}).get(a, 0)
                total += k
                if k:
                    n_p += 1; w_p += g["winner"] == i
                else:
                    n_n += 1; w_n += g["winner"] == i
        copies = cfg["actions"].get(a, 0)
        cards[a] = dict(
            plays_per_game=round(total / len(mirror), 2),
            use_rate=round(total / len(mirror) / max(1, copies), 2),
            wr_played=round(w_p / max(1, n_p), 3), wr_not=round(w_n / max(1, n_n), 3),
            lift=round(w_p / max(1, n_p) - w_n / max(1, n_n), 3),
        )
    m["cards"] = cards
    if players == 2:
        # skill expression
        sr = run(cfg, ["Smart", "Random"], n // 2, seed + 5)
        m["smart_vs_random"] = round(sum(g["seats"][g["winner"]] == "Smart" for g in sr) / len(sr), 3)
        # strategy diversity: round robin of personas
        if not quick:
            per = ["Smart", "Builder", "Raider", "Hoarder"]
            pw, pn = defaultdict(int), defaultdict(int)
            for i, a in enumerate(per):
                for b in per[i + 1:]:
                    gs = run(cfg, [a, b], n // 4, seed + hash(a + b) % 1000)
                    for g in gs:
                        for s in g["seats"]:
                            pn[s] += 1
                        pw[g["seats"][g["winner"]]] += 1
            m["persona_wr"] = {p: round(pw[p] / pn[p], 3) for p in per}
    else:
        if not quick:
            per = ["Smart", "Builder", "Raider", "Hoarder"][:players]
            gs = run(cfg, per, n, seed + 11)
            pw = defaultdict(int)
            for g in gs:
                pw[g["seats"][g["winner"]]] += 1
            m["persona_wr"] = {p: round(pw[p] / len(gs), 3) for p in per}
    m["scorecard"] = scorecard(m, cfg, players)
    return m


def band(x, lo, hi, step):
    """10 inside [lo,hi], minus 1 per `step` outside, floor 1."""
    if lo <= x <= hi:
        return 10.0
    d = (lo - x) if x < lo else (x - hi)
    return max(1.0, round(10 - d / step, 1))


def scorecard(m, cfg, players):
    fair = 1 / players
    s = {}
    s["Fairness (seat balance)"] = band(m["first_wr"], fair - 0.025, fair + 0.025, 0.02)
    s["Pace (rounds)"] = band(m["rounds_mean"], 7, 12, 1.0)
    if "smart_vs_random" in m:
        s["Skill rewarded"] = band(m["smart_vs_random"], 0.75, 0.92, 0.03)
    if "persona_wr" in m:
        vals = list(m["persona_wr"].values())
        spread = max(vals) - min(vals)
        s["Many paths to win"] = band(spread, 0, 0.12 if players == 2 else 0.10, 0.03)
    # the mid-game leader should usually (not always) win; 'comeback' = leader did NOT win
    lo, hi = {2: (0.25, 0.42), 3: (0.35, 0.50), 4: (0.40, 0.55)}[players]
    s["Comebacks (but leading matters)"] = band(m["comeback"], lo, hi, 0.03)
    s["Close finishes"] = band(m["close_games"], 0.5, 0.85, 0.04)
    s["Interaction"] = band(m["attacks_per_player_round"], 0.25, 0.6, 0.05)
    # a card is unhealthy if it is usually dead in hand (rarely playable) or, when
    # measured causally (card_power), swings a game by more than 6 points of win-rate.
    bad = 0
    power = m.get("card_power", {})
    for a, c in m["cards"].items():
        if a in ("Nu-uh!",) or a not in cfg["actions"]:
            continue
        if c["use_rate"] < 0.25 or abs(power.get(a, 0)) > 0.06:
            bad += 1
    s["Every card matters"] = max(1.0, 10.0 - 1.5 * bad)
    s["Decisive (no stalls)"] = band(m["timeout"], 0, 0.01, 0.01)
    s["Meaningful choices"] = band(m["options_per_decision"], 6, 25, 1.0)
    s["OVERALL"] = round(sum(s.values()) / len(s), 2)
    return s


def show(name, m):
    print(f"\n=== {name}")
    for k, v in m.items():
        if k in ("cards", "scorecard"):
            continue
        print(f"  {k}: {v}")
    print("  cards:")
    for a, c in m["cards"].items():
        print(f"    {a:24s} {c}")
    print("  scorecard:", m["scorecard"])


if __name__ == "__main__":
    show("BASELINE (rules as written)", summarize(make_cfg()))


def card_power(cfg, n=3000, seed=3, players=2):
    """Causal power of each card: seat-0 win-rate when it starts holding one copy,
    minus seat-0 win-rate normally."""
    base = run(cfg, ["Smart"] * players, n, seed, rotate=False)
    b = sum(g["winner"] == 0 for g in base) / len(base)
    out = {}
    names = list(cfg["actions"]) + sorted({s for s, _, _ in cfg["art"]})[:0]
    for a in names:
        c2 = dict(cfg); c2["gift"] = a
        gs = run(c2, ["Smart"] * players, n, seed, rotate=False)
        out[a] = round(sum(g["winner"] == 0 for g in gs) / len(gs) - b, 3)
    return round(b, 3), out
