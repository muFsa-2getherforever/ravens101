"""
Dearest Art Collector -- rules engine + bots for balance simulation.

Everything the rulebook thumbnails did not make legible is an ASSUMPTION and lives
in CONFIG so it can be corrected and re-run.  See sim/README.md.
"""
import random
from collections import defaultdict
from copy import deepcopy

# ---------------------------------------------------------------- base config
BASE = {
    # subtype -> (category, copies).  40 art cards total.
    "collections": {
        "Ceramics": ("Craft", 3), "Embroidery": ("Craft", 3), "Origami": ("Craft", 3),
        "Basket Weaving": ("Craft", 2),
        "Nudes": ("Painting", 3), "Portrait": ("Painting", 4), "Landscape": ("Painting", 3),
        "Still Life": ("Painting", 5), "Anatomy": ("Painting", 3),
        "Bronze Cast": ("Sculpture", 3), "Stone Carving": ("Sculpture", 3),
        "Wood Carving": ("Sculpture", 3), "Welding": ("Sculpture", 2),
    },
    # points for a COMPLETE vertical collection, by size
    "set_value": {2: 3, 3: 5, 4: 7, 5: 9},
    # action card counts (32 total)
    "actions": {
        "Artist's Call": 4,       # draw 2
        "Board Review": 3,        # steal 1 card from an opponent's INCOMPLETE column
        "Corporate Merger": 3,    # swap one of your loose cards for one of theirs
        "Start a Riot": 3,        # every opponent discards 1 random hand card
        "Fire at the Warehouse": 3,  # destroy one opponent INCOMPLETE column
        "Blockbuster Show": 3,    # steal a COMPLETE collection
        "Nu-uh!": 4,              # cancel an action aimed at you
        "Permit": 3,              # +2 plays this turn
        "Installation": 3,        # wild: counts as one card in any column
        "Artist's Seal": 3,       # lock a column: immune to all theft/destruction
    },
    "hand_start": 5, "draw": 2, "draw_empty": 5, "plays": 3, "hand_limit": 7,
    # win condition
    "win": "sets",            # "sets" | "points" | "museum"
    "win_sets": 3,
    "win_points": 20,
    # horizontal (breadth) scoring variants
    "horizontal": None,       # None | "wing" | "retrospective" | "gallery_row"
    "wing_bonus": 3,          # per extra complete set in same category
    "retro_bonus": 4,         # one card of every subtype in a category
    "partial_points": False,  # loose (incomplete) cards score 1 each
    "sprawl_penalty": 0,      # -N per incomplete column at scoring
    "max_columns": None,      # gallery wall limit
    "seal_complete_only": False,
    "blockbuster_needs_full_turn": False,  # Blockbuster costs all 3 plays
    "fire_max_size": None,    # Fire can only burn columns of <= N cards
    "nuuh_counter": True,     # Nu-uh can be Nu-uh'd
    "catchup_draw": False,    # player with fewest sets draws +1
    "max_rounds": 60,
}

ACTION_ATTACKS = {"Board Review", "Corporate Merger", "Start a Riot",
                  "Fire at the Warehouse", "Blockbuster Show"}


class Card:
    __slots__ = ("kind", "name", "cat", "uid")

    def __init__(self, kind, name, cat, uid):
        self.kind, self.name, self.cat, self.uid = kind, name, cat, uid

    def __repr__(self):
        return self.name


class Column:
    """A vertical stack of one subtype on a player's wall."""
    __slots__ = ("sub", "cards", "sealed")

    def __init__(self, sub):
        self.sub, self.cards, self.sealed = sub, [], False


class Player:
    def __init__(self, idx, bot):
        self.idx, self.bot = idx, bot
        self.hand = []
        self.wall = {}  # sub -> Column

    def col(self, sub):
        return self.wall.get(sub)


class Game:
    def __init__(self, cfg, bots, rng, log_actions=False):
        self.cfg, self.rng = cfg, rng
        self.size = {s: n for s, (c, n) in cfg["collections"].items()}
        self.cat = {s: c for s, (c, n) in cfg["collections"].items()}
        self.players = [Player(i, b) for i, b in enumerate(bots)]
        deck, uid = [], 0
        for s, (c, n) in cfg["collections"].items():
            for _ in range(n):
                deck.append(Card("art", s, c, uid)); uid += 1
        for a, n in cfg["actions"].items():
            for _ in range(n):
                deck.append(Card("action", a, None, uid)); uid += 1
        rng.shuffle(deck)
        self.deck, self.discard = deck, []
        for p in self.players:
            p.hand = [self.deck.pop() for _ in range(cfg["hand_start"])]
        self.round = 0
        self.winner = None
        self.ended_by = None
        self.stats = defaultdict(int)
        self.action_plays = []  # (player, action, effective)
        self.lead_history = []
        self.turns_taken = 0

    # ------------------------------------------------------------- helpers
    def draw(self, p, n):
        for _ in range(n):
            if not self.deck:
                if not self.discard:
                    return
                self.deck, self.discard = self.discard, []
                self.rng.shuffle(self.deck)
                self.stats["reshuffles"] += 1
            p.hand.append(self.deck.pop())

    def complete(self, p, sub):
        c = p.wall.get(sub)
        return c is not None and len(c.cards) >= self.size[sub]

    def complete_sets(self, p):
        return [s for s in p.wall if self.complete(p, s)]

    def score(self, p):
        cfg = self.cfg
        pts = 0
        comp = self.complete_sets(p)
        for s in comp:
            pts += cfg["set_value"][self.size[s]]
        if cfg["partial_points"]:
            for s, c in p.wall.items():
                if s not in comp:
                    pts += len(c.cards)
        if cfg["sprawl_penalty"]:
            pts -= cfg["sprawl_penalty"] * sum(1 for s, c in p.wall.items() if s not in comp and c.cards)
        h = cfg["horizontal"]
        if h == "wing":
            bycat = defaultdict(int)
            for s in comp:
                bycat[self.cat[s]] += 1
            pts += sum(cfg["wing_bonus"] * (n - 1) for n in bycat.values() if n > 1)
        elif h == "retrospective":
            for cat in set(self.cat.values()):
                subs = [s for s in self.size if self.cat[s] == cat]
                if all(s in p.wall and p.wall[s].cards for s in subs):
                    pts += cfg["retro_bonus"]
        elif h == "gallery_row":
            cats = {self.cat[s] for s in comp}
            if len(cats) == 3:
                pts += cfg["retro_bonus"]
        return pts

    def progress(self, p):
        """Public 'who is ahead' heuristic, used for comeback/lead stats."""
        v = self.score(p) * 1.0
        for s, c in p.wall.items():
            if not self.complete(p, s):
                v += 0.6 * len(c.cards) / self.size[s] * self.cfg["set_value"][self.size[s]]
        return v

    def check_win(self, p):
        cfg = self.cfg
        if cfg["win"] == "sets":
            return len(self.complete_sets(p)) >= cfg["win_sets"]
        if cfg["win"] == "points":
            return self.score(p) >= cfg["win_points"]
        if cfg["win"] == "museum":
            return len({self.cat[s] for s in self.complete_sets(p)}) >= 3
        return False

    def opponents(self, p):
        return [q for q in self.players if q is not p]

    # -------------------------------------------------------------- placing
    def can_place(self, p, sub):
        c = p.wall.get(sub)
        if c is None:
            mc = self.cfg["max_columns"]
            return mc is None or len([x for x in p.wall.values() if x.cards]) < mc
        return len(c.cards) < self.size[sub]

    def place(self, p, card, sub):
        c = p.wall.get(sub)
        if c is None:
            c = p.wall[sub] = Column(sub)
        c.cards.append(card)

    def remove_column_if_empty(self, p, sub):
        c = p.wall.get(sub)
        if c is not None and not c.cards:
            del p.wall[sub]

    # ------------------------------------------------------------- nu-uh
    def resolve_block(self, attacker, target, action, value):
        """Returns True if the action goes through. Chains Nu-uh."""
        cur_def, cur_att = target, attacker
        blocked = False
        while True:
            nu = [c for c in cur_def.hand if c.name == "Nu-uh!"]
            if not nu:
                return not blocked
            if not cur_def.bot.use_nuuh(self, cur_def, cur_att, action, value if cur_def is target else -value):
                return not blocked
            card = nu[0]
            cur_def.hand.remove(card); self.discard.append(card)
            self.stats["nuuh"] += 1
            blocked = not blocked
            if not self.cfg["nuuh_counter"]:
                return not blocked
            cur_def, cur_att = cur_att, cur_def

    # ------------------------------------------------------------- turn
    def legal_moves(self, p, plays_left):
        moves = []
        for card in p.hand:
            if card.kind == "art":
                if self.can_place(p, card.name):
                    moves.append(("art", card, card.name, None))
            else:
                a = card.name
                if a == "Nu-uh!":
                    continue
                if a == "Artist's Call":
                    moves.append(("act", card, None, None))
                elif a == "Permit":
                    moves.append(("act", card, None, None))
                elif a == "Installation":
                    for s, c in p.wall.items():
                        if len(c.cards) < self.size[s]:
                            moves.append(("act", card, s, None))
                elif a == "Artist's Seal":
                    for s, c in p.wall.items():
                        if c.sealed or not c.cards:
                            continue
                        if self.cfg["seal_complete_only"] and not self.complete(p, s):
                            continue
                        moves.append(("act", card, s, None))
                elif a == "Start a Riot":
                    if any(q.hand for q in self.opponents(p)):
                        moves.append(("act", card, None, None))
                elif a == "Blockbuster Show":
                    if self.cfg["blockbuster_needs_full_turn"] and plays_left < self.cfg["plays"]:
                        continue
                    for q in self.opponents(p):
                        for s in self.complete_sets(q):
                            if not q.wall[s].sealed and self.can_receive(p, s):
                                moves.append(("act", card, s, q))
                elif a == "Fire at the Warehouse":
                    fm = self.cfg["fire_max_size"]
                    for q in self.opponents(p):
                        for s, c in q.wall.items():
                            if c.cards and not c.sealed and not self.complete(q, s):
                                if fm is None or len(c.cards) <= fm:
                                    moves.append(("act", card, s, q))
                elif a == "Board Review":
                    for q in self.opponents(p):
                        for s, c in q.wall.items():
                            if c.cards and not c.sealed and not self.complete(q, s) and self.can_place(p, s):
                                moves.append(("act", card, s, q))
                elif a == "Corporate Merger":
                    mine = [s for s, c in p.wall.items() if c.cards and not c.sealed and not self.complete(p, s)]
                    for q in self.opponents(p):
                        for s, c in q.wall.items():
                            if c.cards and not c.sealed and not self.complete(q, s):
                                for m in mine:
                                    if m != s:
                                        moves.append(("act", card, (m, s), q))
        return moves

    def can_receive(self, p, sub):
        c = p.wall.get(sub)
        return c is None or not c.cards

    def apply(self, p, move):
        kind, card, arg, target = move
        p.hand.remove(card)
        if kind == "art":
            self.place(p, card, arg)
            self.stats["art_played"] += 1
            return 1
        a = card.name
        self.discard.append(card)
        effective = True
        cost = 1
        if a == "Artist's Call":
            self.draw(p, 2)
        elif a == "Permit":
            cost = -1  # net +2 plays (costs 1, grants 2)
        elif a == "Installation":
            self.discard.remove(card)
            self.place(p, card, arg)
        elif a == "Artist's Seal":
            p.wall[arg].sealed = True
        elif a == "Start a Riot":
            for q in self.opponents(p):
                if q.hand and self.resolve_block(p, q, a, 1):
                    d = self.rng.choice(q.hand)
                    q.hand.remove(d); self.discard.append(d)
                    self.stats["attack_hits"] += 1
            self.stats["attacks"] += 1
        else:
            value = self.attack_value(p, target, a, arg)
            self.stats["attacks"] += 1
            if not self.resolve_block(p, target, a, value):
                effective = False
            else:
                self.stats["attack_hits"] += 1
                if a == "Blockbuster Show":
                    col = target.wall.pop(arg)
                    p.wall.pop(arg, None)
                    p.wall[arg] = col
                elif a == "Fire at the Warehouse":
                    col = target.wall.pop(arg)
                    self.discard.extend(col.cards)
                elif a == "Board Review":
                    c = target.wall[arg].cards.pop()
                    self.remove_column_if_empty(target, arg)
                    self.place(p, c, arg)
                elif a == "Corporate Merger":
                    m, s = arg
                    mine = p.wall[m].cards.pop(); self.remove_column_if_empty(p, m)
                    theirs = target.wall[s].cards.pop(); self.remove_column_if_empty(target, s)
                    if self.can_place(target, m):
                        self.place(target, mine, m)
                    else:
                        self.discard.append(mine)
                    if self.can_place(p, s):
                        self.place(p, theirs, s)
                    else:
                        self.discard.append(theirs)
        self.action_plays.append((p.idx, a, effective))
        return cost

    def attack_value(self, p, q, a, arg):
        if a == "Blockbuster Show":
            return self.cfg["set_value"][self.size[arg]] * 2
        if a == "Fire at the Warehouse":
            return len(q.wall[arg].cards) * 1.5
        if a == "Board Review":
            return 1.5
        if a == "Corporate Merger":
            return 1
        return 1

    def take_turn(self, p):
        cfg = self.cfg
        n = cfg["draw_empty"] if not p.hand else cfg["draw"]
        if cfg["catchup_draw"]:
            mine = len(self.complete_sets(p))
            if all(len(self.complete_sets(q)) > mine for q in self.opponents(p)):
                n += 1
        self.draw(p, n)
        plays = cfg["plays"]
        while plays > 0:
            moves = self.legal_moves(p, plays)
            self.stats["options"] += len(moves)
            self.stats["decisions"] += 1
            mv = p.bot.choose(self, p, moves, plays)
            if mv is None:
                break
            plays -= self.apply(p, mv)
            if any(self.check_win(q) for q in self.players):
                # mover wins ties
                if self.check_win(p):
                    self.winner = p.idx
                else:
                    self.winner = next(q.idx for q in self.players if self.check_win(q))
                self.ended_by = "win"
                return
        while len(p.hand) > cfg["hand_limit"]:
            d = p.bot.discard(self, p)
            p.hand.remove(d); self.discard.append(d)
            self.stats["forced_discards"] += 1

    def play(self):
        self.round = 0
        while self.round < self.cfg["max_rounds"]:
            self.round += 1
            for p in self.players:
                self.take_turn(p)
                self.turns_taken += 1
                if self.winner is not None:
                    return self
            prog = [self.progress(p) for p in self.players]
            self.lead_history.append(max(range(len(prog)), key=lambda i: (prog[i], -i)))
        # timeout: highest score wins
        sc = [(self.score(p), len(self.complete_sets(p))) for p in self.players]
        best = max(sc)
        self.winner = sc.index(best)
        self.ended_by = "timeout"
        return self


# ==================================================================== bots
class RandomBot:
    name = "Random"

    def __init__(self, rng):
        self.rng = rng

    def choose(self, g, p, moves, plays):
        if not moves or self.rng.random() < 0.15:
            return None
        return self.rng.choice(moves)

    def use_nuuh(self, g, me, attacker, action, value):
        return self.rng.random() < 0.5

    def discard(self, g, p):
        return self.rng.choice(p.hand)


class HeuristicBot:
    """Weighted greedy player.  Personas are just weight presets."""

    def __init__(self, rng, name="Smart", build=1.0, attack=1.0, defend=1.0, hold=0.0, deny=1.0):
        self.rng, self.name = rng, name
        self.wb, self.wa, self.wd, self.hold, self.wdeny = build, attack, defend, hold, deny

    # --- evaluation of a move
    def value(self, g, p, mv, plays):
        kind, card, arg, q = mv
        cfg = g.cfg
        size = g.size
        need_sets = cfg["win_sets"]
        if kind == "art" or (card.name == "Installation"):
            sub = arg
            col = p.wall.get(sub)
            have = len(col.cards) if col else 0
            sv = cfg["set_value"][size[sub]]
            remaining = size[sub] - have - 1
            # cards of this sub still unseen (deck/hands)
            seen = sum(len(x.wall[sub].cards) for x in g.players if sub in x.wall)
            seen += sum(1 for c in g.discard if c.name == sub)
            seen += sum(1 for c in p.hand if c.name == sub)
            unseen = size[sub] - seen
            v = 0.0
            if remaining == 0:
                v = 10 + sv
                if len(g.complete_sets(p)) + 1 >= need_sets:
                    v += 100
                if cfg["win"] == "points" and g.score(p) + sv >= cfg["win_points"]:
                    v += 100
            else:
                in_hand = sum(1 for c in p.hand if c.name == sub and c is not card)
                feas = 1.0 if remaining <= in_hand else (0.3 + 0.7 * min(1, unseen / max(1, remaining - in_hand)))
                v = (1 + 2.5 * have + sv * 0.3) * feas
                # exposure risk of committing a loose card
                v -= self.hold * 2.5
            if card.name == "Installation":
                v -= 1.5  # wild is flexible: slight cost to spend it
            # horizontal bonuses
            if cfg["horizontal"] == "retrospective" and col is None:
                v += 1.5
            if cfg["horizontal"] == "wing" and remaining == 0:
                v += sum(1 for s in g.complete_sets(p) if g.cat[s] == g.cat[sub]) * cfg["wing_bonus"]
            if cfg["sprawl_penalty"] and col is None:
                v -= cfg["sprawl_penalty"] * 1.5
            return v * self.wb
        a = card.name
        if a == "Artist's Call":
            return (3.5 if len(p.hand) <= 4 else 1.5) + (0.5 if plays == 1 else 0)
        if a == "Permit":
            useful = sum(1 for m in g.legal_moves(p, plays) if m[0] == "art")
            return 0.5 + 1.5 * min(2, useful) - 1
        if a == "Artist's Seal":
            comp = g.complete(p, arg)
            bb_out = sum(1 for c in g.deck + [c for x in g.opponents(p) for c in x.hand] if c.name == "Blockbuster Show")
            if comp:
                return (2 + 2 * bb_out) * self.wd
            return (0.5 + len(p.wall[arg].cards) * 0.6) * self.wd
        if a == "Start a Riot":
            return sum(min(len(x.hand), 6) for x in g.opponents(p)) * 0.4 * self.wa
        lead_mult = 1.0
        if q is not None:
            # deny the leader
            qs = len(g.complete_sets(q))
            lead_mult = 1 + self.wdeny * 0.6 * qs
            if qs + 1 >= need_sets:
                lead_mult += self.wdeny * 1.5
        if a == "Blockbuster Show":
            sv = cfg["set_value"][size[arg]]
            v = 12 + sv
            if len(g.complete_sets(p)) + 1 >= need_sets:
                v += 100
            return v * self.wa * lead_mult
        if a == "Fire at the Warehouse":
            n = len(q.wall[arg].cards)
            frac = n / size[arg]
            return (1 + 5 * frac * frac + n * 0.5) * self.wa * lead_mult
        if a == "Board Review":
            mine = len(p.wall[arg].cards) if arg in p.wall else 0
            v = 1.5 + mine * 1.5
            if mine + 1 >= size[arg]:
                v += 10
                if len(g.complete_sets(p)) + 1 >= need_sets:
                    v += 100
            return v * self.wa * lead_mult
        if a == "Corporate Merger":
            m, s = arg
            mine_s = len(p.wall[s].cards) if s in p.wall else 0
            v = mine_s * 1.5 - len(p.wall[m].cards) * 1.0 + 0.5
            if mine_s + 1 >= size[s]:
                v += 10
            return v * self.wa * lead_mult
        return 0

    def choose(self, g, p, moves, plays):
        if not moves:
            return None
        best, bv = None, 0.4
        for mv in moves:
            v = self.value(g, p, mv, plays) + self.rng.random() * 0.3
            if v > bv:
                best, bv = mv, v
        return best

    def use_nuuh(self, g, me, attacker, action, value):
        threshold = 2.5 / max(0.3, self.wd)
        if action == "Blockbuster Show":
            return True
        return abs(value) >= threshold

    def discard(self, g, p):
        def keep(c):
            if c.kind == "action":
                return {"Blockbuster Show": 9, "Nu-uh!": 7, "Fire at the Warehouse": 5,
                        "Board Review": 5, "Artist's Seal": 4, "Installation": 6}.get(c.name, 3)
            col = p.wall.get(c.name)
            have = len(col.cards) if col else 0
            return 2 + have * 2 + sum(1 for x in p.hand if x.name == c.name)
        return min(p.hand, key=keep)


def persona(name, rng):
    presets = {
        "Smart": dict(build=1.0, attack=1.0, defend=1.0, hold=0.0, deny=1.0),
        "Builder": dict(build=1.4, attack=0.35, defend=0.6, hold=0.0, deny=0.3),
        "Raider": dict(build=0.8, attack=1.8, defend=0.6, hold=0.0, deny=1.5),
        "Turtle": dict(build=1.0, attack=0.7, defend=2.0, hold=0.6, deny=0.6),
    }
    if name == "Random":
        return RandomBot(rng)
    return HeuristicBot(rng, name=name, **presets[name])


def make_cfg(**overrides):
    cfg = deepcopy(BASE)
    for k, v in overrides.items():
        if k in ("actions", "collections", "set_value") and isinstance(v, dict):
            cfg[k].update(v)
            cfg[k] = {kk: vv for kk, vv in cfg[k].items() if vv}
        else:
            cfg[k] = v
    return cfg
