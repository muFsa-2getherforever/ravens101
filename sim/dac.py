"""
Dearest Art Collector -- rules engine + AI players for balance simulation.

Rules transcribed from the final print files (art cards) and the rulebook
pages.  Anything the rulebook leaves open is a CONFIG switch, so every
interpretation can be tested.  See sim/README.md.
"""
import random
from collections import defaultdict
from copy import deepcopy

# ------------------------------------------------------------------ the deck
# (set, category, [(value, installation_marked), ...])  -- read off the 40 card files
ART_CARDS = [
    ("Wood Carving", "Sculpture", [(1, 0), (1, 0), (2, 0)]),
    ("Bronze Cast", "Sculpture", [(1, 0), (1, 0), (2, 0), (3, 0)]),
    ("Stone Carving", "Sculpture", [(1, 0), (1, 0), (1, 0)]),
    ("Welding", "Sculpture", [(1, 1), (1, 1)]),
    ("Nudes", "Painting", [(1, 0), (2, 1), (2, 0)]),
    ("Portrait", "Painting", [(1, 0), (1, 1), (2, 0), (3, 0)]),
    ("Landscape", "Painting", [(1, 0), (1, 0), (2, 1)]),
    ("Still Life", "Painting", [(1, 0), (1, 0), (1, 0), (2, 1), (3, 0)]),
    ("Anatomy", "Painting", [(1, 0), (2, 1), (3, 0)]),
    ("Ceramics", "Craft", [(1, 1), (2, 0), (3, 0)]),
    ("Embroidery", "Craft", [(1, 0), (2, 0), (3, 0)]),
    ("Origami", "Craft", [(1, 1), (2, 0)]),
    ("Weaving", "Craft", [(2, 0), (2, 1)]),
]

BASE = {
    "art": ART_CARDS,
    # ASSUMED split of the 32 action cards (exact counts not in the files received)
    "actions": {
        "Board Review": 3, "Start a Riot": 3, "Corporate Merger": 3,
        "Artist's Call": 3, "Fire at the Warehouse": 3, "Nu-uh!": 4,
        "Permit": 4, "Installation": 4, "Artist's Seal": 3, "Blockbuster Show": 2,
    },
    "hand_start": 7, "draw": 2, "draw_empty": 5, "plays": 2, "hand_limit": 7,
    "win_points": 21, "win_sets": 2,
    "complete_bonus": 1, "inst_bonus": 3,
    "two_kind_bonus": 4,
    "two_kind_mode": "once",      # once | per_pair | scaling (2:+4, 3:+9)
    "permit_points": 2,
    "seal_mode": "double",        # double | plus2
    "blockbuster_mode": "static",  # static (+1/complete set) | accumulate (+1/set each of your turns)
    "inst_rule": "category",      # the two marked artworks must differ by: category | set
    # --- knobs for variants -------------------------------------------------
    "call_scope": "all",          # all | one_player | must_own
    "fire_scope": "all",          # all (incl. you) | opponents | one_player
    "merger_no_sculpture": True,
    "riot_mode": "skip",          # skip | skip_draw (they still play) | discard2
    "exhibition_bonus": 0,        # horizontal: one complete set in each of the 3 categories
    "row_bonus_per_extra": 0,     # horizontal: +N per extra set beyond 2 in a category row
    "sprawl_penalty": 0,          # -N per started-but-incomplete set column
    "loose_cards_score": True,    # incomplete columns still score their card values
    "catchup_draw": False,        # player(s) with lowest score draw +1
    "max_rounds": 40,
    "gift": None,
    "max_attacks_per_turn": None,
    "market": 0,                  # face-up 'Auction House' cards you may draw instead of blind
    "bb_flat": 0,                 # Blockbuster also worth flat points
    "fire_cards": 1,              # artworks each Fire victim loses
    "loose_mode": "face",         # face | flat1 | half  (value of cards in unfinished columns)
    "inst_counts_as_set": True,   # does a finished installation count toward the 2 collections?
    "wing_bonus": 0,              # horizontal: +N per started set beyond 2 in one category row
    "survey_bonus": 0,            # horizontal: one card of EVERY set in a category
    "survey_counts_as_set": False,
    "debut_bonus": 0,             # finish a collection with 2+ cards played the same turn
}

ATTACKS = {"Artist's Call", "Fire at the Warehouse", "Corporate Merger", "Board Review", "Start a Riot"}


class Card:
    __slots__ = ("kind", "name", "cat", "value", "inst", "uid")

    def __init__(self, kind, name, cat, value, inst, uid):
        self.kind, self.name, self.cat, self.value, self.inst, self.uid = kind, name, cat, value, inst, uid

    def __repr__(self):
        return f"{self.name}{self.value if self.kind == 'art' else ''}"


class Col:
    __slots__ = ("key", "kind", "cards", "permit", "seal", "debut", "fresh")

    def __init__(self, key, kind):
        self.key, self.kind, self.cards, self.permit, self.seal = key, kind, [], None, None
        self.debut, self.fresh = False, 0

    def copy(self):
        c = Col(self.key, self.kind)
        c.cards = list(self.cards); c.permit = self.permit; c.seal = self.seal
        c.debut, c.fresh = self.debut, self.fresh
        return c


class Player:
    __slots__ = ("idx", "bot", "hand", "gal", "bbs", "bb_tokens", "skip", "inst_n")

    def __init__(self, idx, bot):
        self.idx, self.bot = idx, bot
        self.hand, self.gal, self.bbs = [], {}, []
        self.bb_tokens, self.skip, self.inst_n = 0, False, 0

    def copy(self):
        p = Player(self.idx, self.bot)
        p.hand = list(self.hand); p.gal = {k: c.copy() for k, c in self.gal.items()}
        p.bbs = list(self.bbs); p.bb_tokens = self.bb_tokens; p.skip = self.skip; p.inst_n = self.inst_n
        return p


class Game:
    def __init__(self, cfg, bots, rng):
        self.cfg, self.rng = cfg, rng
        self.size, self.cat = {}, {}
        deck, uid = [], 0
        self.cat_sets = defaultdict(int)
        for s, cat, cards in cfg["art"]:
            self.size[s], self.cat[s] = len(cards), cat
            self.cat_sets[cat] += 1
            for v, i in cards:
                deck.append(Card("art", s, cat, v, bool(i), uid)); uid += 1
        for a, n in cfg["actions"].items():
            for _ in range(n):
                deck.append(Card("action", a, None, 0, False, uid)); uid += 1
        rng.shuffle(deck)
        self.deck, self.discard = deck, []
        self.players = [Player(i, b) for i, b in enumerate(bots)]
        for p in self.players:
            p.hand = [deck.pop() for _ in range(cfg["hand_start"] + (cfg.get("later_seat_extra", 0) if p.idx else 0))]
        gift = cfg.get("gift")
        if gift:  # card-power test: seat 0 starts with one copy of `gift`
            src = next((c for c in deck if c.name == gift), None) or \
                next((c for q in self.players[1:] for c in q.hand if c.name == gift), None)
            if src is not None and not any(c.name == gift for c in self.players[0].hand):
                for q in self.players[1:]:
                    if src in q.hand:
                        q.hand.remove(src); q.hand.append(deck.pop())
                if src in deck:
                    deck.remove(src)
                back = self.players[0].hand.pop(rng.randrange(len(self.players[0].hand)))
                self.players[0].hand.append(src)
                deck.insert(rng.randrange(len(deck) + 1), back)
        self.round, self.winner, self.ended_by = 0, None, None
        self.sim = False  # True on throw-away clones used for look-ahead
        self.log = defaultdict(int)
        self.plays = []        # (pidx, action_name, went_through)
        self.leader_by_round = []
        self.score_by_round = []
        self.prog_by_round = []
        self.market = []
        if cfg["market"]:
            self.refill_market()

    def clone(self):
        g = Game.__new__(Game)
        g.cfg, g.rng, g.size, g.cat, g.cat_sets = self.cfg, self.rng, self.size, self.cat, self.cat_sets
        g.deck, g.discard = self.deck, []
        g.players = [p.copy() for p in self.players]
        g.round, g.winner, g.ended_by, g.sim = self.round, None, None, True
        g.log = defaultdict(int); g.plays = []; g.market = list(self.market)
        return g

    # ------------------------------------------------------------- scoring
    def complete(self, col):
        if col.kind == "set":
            return len(col.cards) >= self.size[col.key]
        arts = [c for c in col.cards if c.kind == "art"]
        has_inst = any(c.kind == "action" for c in col.cards)
        if not has_inst or len(arts) < 2:
            return False
        a, b = arts[0], arts[1]
        if self.cfg["inst_rule"] == "category":
            return a.cat != b.cat
        return a.name != b.name

    def col_cat(self, col):
        return self.cat[col.key] if col.kind == "set" else "Installation"

    def completed(self, p):
        out = [c for c in p.gal.values() if self.complete(c)
               and (c.kind == "set" or self.cfg["inst_counts_as_set"])]
        if self.cfg["survey_counts_as_set"]:
            started = defaultdict(int)
            for c in p.gal.values():
                if c.kind == "set" and c.cards:
                    started[self.cat[c.key]] += 1
            out += [None] * sum(1 for cat, n in started.items() if n == self.cat_sets[cat])
        return out

    def col_points(self, col):
        cfg = self.cfg
        comp = self.complete(col)
        if not comp and not cfg["loose_cards_score"]:
            base = 0
        elif not comp and cfg["loose_mode"] == "flat1":
            base = sum(1 for c in col.cards if c.kind == "art")
        elif not comp and cfg["loose_mode"] == "half":
            base = sum(c.value for c in col.cards) // 2
        else:
            base = sum(c.value for c in col.cards)
        if comp:
            base += cfg["inst_bonus"] if col.kind == "inst" else cfg["complete_bonus"]
        if comp and col.debut:
            base += cfg["debut_bonus"]
        if col.seal is not None:
            base = base * 2 if cfg["seal_mode"] == "double" else base + 2
        if col.permit is not None:
            base += cfg["permit_points"]
        return base

    def score(self, p):
        cfg = self.cfg
        pts = sum(self.col_points(c) for c in p.gal.values())
        comp = self.completed(p)
        bycat = defaultdict(int)
        for c in comp:
            if c is not None:
                bycat[self.col_cat(c)] += 1
        for n in bycat.values():
            if n >= 2:
                if cfg["two_kind_mode"] == "once":
                    pts += cfg["two_kind_bonus"]
                elif cfg["two_kind_mode"] == "per_pair":
                    pts += cfg["two_kind_bonus"] * (n // 2)
                else:  # scaling row: 2 -> +4, 3 -> +9, 4 -> +16
                    pts += cfg["two_kind_bonus"] + (n - 2) * (cfg["two_kind_bonus"] + 1)
            if n > 2:
                pts += cfg["row_bonus_per_extra"] * (n - 2)
        if cfg["wing_bonus"] or cfg["survey_bonus"]:
            started = defaultdict(set)
            for c in p.gal.values():
                if c.kind == "set" and c.cards:
                    started[self.cat[c.key]].add(c.key)
            for cat, ks in started.items():
                if cfg["wing_bonus"]:
                    pts += cfg["wing_bonus"] * max(0, len(ks) - 2)
                if cfg["survey_bonus"] and len(ks) == self.cat_sets[cat]:
                    pts += cfg["survey_bonus"]
        if cfg["exhibition_bonus"] and all(bycat.get(k) for k in ("Painting", "Sculpture", "Craft")):
            pts += cfg["exhibition_bonus"]
        if cfg["sprawl_penalty"]:
            pts -= cfg["sprawl_penalty"] * sum(1 for c in p.gal.values() if c.kind == "set" and not self.complete(c))
        if cfg["blockbuster_mode"] == "static":
            pts += len(p.bbs) * (len(comp) + cfg["bb_flat"])
        else:
            pts += p.bb_tokens
        return pts

    def breakdown(self, p):
        """Where a player's points come from (for 'how do people win' analysis)."""
        cfg = self.cfg
        b = defaultdict(float)
        comp = [c for c in p.gal.values() if self.complete(c)]
        for col in p.gal.values():
            done = self.complete(col)
            cards = sum(c.value for c in col.cards)
            if done:
                b["complete-collection cards"] += cards
                b["completion bonus (+1 / installation +3)"] += cfg["inst_bonus"] if col.kind == "inst" else cfg["complete_bonus"]
            elif cfg["loose_cards_score"]:
                b["loose cards (unfinished columns)"] += cards
            if col.permit is not None:
                b["Permit"] += cfg["permit_points"]
            if col.seal is not None:
                base = (cards if (done or cfg["loose_cards_score"]) else 0) + (
                    (cfg["inst_bonus"] if col.kind == "inst" else cfg["complete_bonus"]) if done else 0)
                b["Artist's Seal"] += base if cfg["seal_mode"] == "double" else 2
        total = self.score(p)
        b["Two of a Kind / horizontal / Blockbuster"] = total - sum(b.values())
        b["_installations_completed"] = sum(1 for c in comp if c.kind == "inst")
        b["_sets"] = len(comp)
        b["_two_kind"] = int(any(n >= 2 for n in self._bycat(comp).values()))
        return dict(b)

    def _bycat(self, comp):
        d = defaultdict(int)
        for c in comp:
            d[self.col_cat(c)] += 1
        return d

    def has_won(self, p):
        return self.score(p) >= self.cfg["win_points"] and len(self.completed(p)) >= self.cfg["win_sets"]

    # -------------------------------------------------------------- utils
    def draw(self, p, n):
        for _ in range(n):
            if not self.deck:
                if not self.discard:
                    return
                self.deck, self.discard = self.discard, []
                self.rng.shuffle(self.deck)
                self.log["reshuffles"] += 1
            p.hand.append(self.deck.pop())

    def refill_market(self):
        while len(self.market) < self.cfg["market"]:
            if not self.deck:
                if not self.discard:
                    return
                self.deck, self.discard = self.discard, []
                self.rng.shuffle(self.deck)
            self.market.append(self.deck.pop())

    def opps(self, p):
        return [q for q in self.players if q is not p]

    def remove_card(self, p, col, card):
        col.cards.remove(card)
        if not col.cards:
            del p.gal[col.key]
            for att in (col.permit, col.seal):
                if att is not None:
                    self.discard.append(att)

    def add_art(self, p, card, key=None):
        key = key or card.name
        col = p.gal.get(key)
        if col is None:
            col = p.gal[key] = Col(key, "set")
        col.cards.append(card)

    def inst_fits(self, col, card):
        arts = [c for c in col.cards if c.kind == "art"]
        if len(arts) >= 2:
            return False
        if arts:
            a = arts[0]
            if self.cfg["inst_rule"] == "category" and a.cat == card.cat:
                return False
            if a.name == card.name:
                return False
        return True

    # ------------------------------------------------------------- moves
    def legal_moves(self, p):
        cfg = self.cfg
        mv = []
        seen = set()
        for card in p.hand:
            sig = (card.kind, card.name, card.value, card.inst)
            if sig in seen:
                continue
            seen.add(sig)
            if card.kind == "art":
                mv.append(("art", card, card.name))
                if card.inst:
                    for k, col in p.gal.items():
                        if col.kind == "inst" and self.inst_fits(col, card):
                            mv.append(("art", card, k))
                continue
            a = card.name
            if a == "Permit":
                for k, col in p.gal.items():
                    if col.permit is None:
                        mv.append(("permit", card, k))
            elif a == "Artist's Seal":
                for k, col in p.gal.items():
                    if col.seal is None and self.complete(col):
                        mv.append(("seal", card, k))
            elif a == "Blockbuster Show":
                mv.append(("bb", card))
            elif a == "Installation":
                mv.append(("inst", card))
            elif a == "Start a Riot":
                for q in self.opps(p):
                    if not q.skip:
                        mv.append(("riot", card, q.idx))
            elif a == "Fire at the Warehouse":
                if cfg["fire_scope"] == "one_player":
                    for q in self.opps(p):
                        if self.loose_art(q):
                            mv.append(("fire", card, q.idx))
                elif any(self.loose_art(q) for q in self.opps(p)):
                    mv.append(("fire", card))
            elif a == "Artist's Call":
                sets = set()
                for q in self.opps(p):
                    for k, col in q.gal.items():
                        if col.kind == "set" and col.seal is None and col.cards:
                            sets.add(k)
                for s in sets:
                    if cfg["call_scope"] in ("must_own", "must_own_one") and s not in p.gal:
                        continue
                    if cfg["call_scope"] in ("one_player", "must_own_one"):
                        for q in self.opps(p):
                            col = q.gal.get(s)
                            if col and col.seal is None:
                                mv.append(("call", card, (s, q.idx)))
                    else:
                        mv.append(("call", card, (s, None)))
            elif a == "Corporate Merger":
                mine = self.swappable(p)
                if not mine:
                    continue
                give = min(mine, key=lambda x: (x[1].value, len(x[0].cards)))
                for q in self.opps(p):
                    for col, c in self.swappable(q, best=True):
                        if c.name != give[1].name:
                            mv.append(("merger", card, (give[0].key, give[1], q.idx, col.key, c)))
            elif a == "Board Review":
                for q in self.opps(p):
                    for k, col in q.gal.items():
                        if col.permit is not None:
                            for mk, mcol in p.gal.items():
                                if mcol.permit is None:
                                    mv.append(("review", card, (q.idx, "permit", k, mk)))
                        if col.seal is not None:
                            for mk, mcol in p.gal.items():
                                if mcol.seal is None and self.complete(mcol):
                                    mv.append(("review", card, (q.idx, "seal", k, mk)))
                    if q.bbs:
                        mv.append(("review", card, (q.idx, "bb", None, None)))
        return mv

    def loose_art(self, p):
        return [(col, c) for col in p.gal.values() if col.seal is None for c in col.cards if c.kind == "art"]

    def swappable(self, p, best=False):
        out = []
        for col in p.gal.values():
            if col.kind != "set" or col.seal is not None:
                continue
            if self.cfg["merger_no_sculpture"] and self.cat[col.key] == "Sculpture":
                continue
            cs = col.cards
            if best:
                out.append((col, max(cs, key=lambda c: c.value)))
            else:
                out.append((col, min(cs, key=lambda c: c.value)))
        return out

    def victims(self, p, move):
        kind = move[0]
        if kind == "riot":
            return [self.players[move[2]]]
        if kind == "merger":
            return [self.players[move[2][2]]]
        if kind == "review":
            return [self.players[move[2][0]]]
        if kind == "call":
            s, qi = move[2]
            if qi is not None:
                return [self.players[qi]]
            return [q for q in self.opps(p) if q.gal.get(s) and q.gal[s].seal is None]
        if kind == "fire":
            fs = self.cfg["fire_scope"]
            if fs == "one_player":
                return [self.players[move[2]]]
            return [q for q in self.opps(p) if self.loose_art(q)]
        return []

    def apply(self, p, move, blocked=()):
        """Apply move.  `blocked` = set of player idx who cancelled it with Nu-uh."""
        cfg = self.cfg
        kind, card = move[0], move[1]
        p.hand.remove(card)
        if kind == "art":
            key = move[2]
            if key in p.gal and p.gal[key].kind == "inst":
                p.gal[key].cards.append(card)
            else:
                self.add_art(p, card)
                col = p.gal[card.name]
                col.fresh += 1
                if self.cfg["debut_bonus"] and col.fresh >= 2 and self.complete(col):
                    col.debut = True
            return
        if kind == "permit":
            p.gal[move[2]].permit = card; return
        if kind == "seal":
            p.gal[move[2]].seal = card; return
        if kind == "bb":
            p.bbs.append(card); return
        if kind == "inst":
            p.inst_n += 1
            k = f"INST{p.idx}-{p.inst_n}"
            col = p.gal[k] = Col(k, "inst")
            col.cards.append(card); return
        self.discard.append(card)
        if kind == "riot":
            q = self.players[move[2]]
            if q.idx not in blocked:
                if cfg["riot_mode"] == "discard2":
                    for _ in range(min(2, len(q.hand))):
                        d = self.rng.choice(q.hand); q.hand.remove(d); self.discard.append(d)
                else:
                    q.skip = cfg["riot_mode"]
        elif kind == "fire":
            fs = cfg["fire_scope"]
            targets = list(self.players) if fs == "all" else self.victims(p, move)
            for q in targets:
                if q.idx in blocked:
                    continue
                for _ in range(cfg["fire_cards"]):
                    la = self.loose_art(q)
                    if not la:
                        break
                    col, c = min(la, key=lambda x: self.burn_cost(q, x[0], x[1]))
                    self.remove_card(q, col, c)
                    self.discard.append(c)
        elif kind == "call":
            s, qi = move[2]
            for q in (self.opps(p) if qi is None else [self.players[qi]]):
                if q.idx in blocked:
                    continue
                col = q.gal.get(s)
                if col is None or col.seal is not None:
                    continue
                for c in list(col.cards):
                    self.remove_card(q, col, c)
                    self.add_art(p, c)
        elif kind == "merger":
            mk, mine, qi, tk, theirs = move[2]
            q = self.players[qi]
            if qi in blocked:
                return
            if mk not in p.gal or mine not in p.gal[mk].cards or tk not in q.gal or theirs not in q.gal[tk].cards:
                return
            self.remove_card(p, p.gal[mk], mine)
            self.remove_card(q, q.gal[tk], theirs)
            self.add_art(p, theirs)
            self.add_art(q, mine)
        elif kind == "review":
            qi, what, k, mk = move[2]
            q = self.players[qi]
            if qi in blocked:
                return
            if what == "bb":
                if q.bbs:
                    p.bbs.append(q.bbs.pop())
            else:
                col = q.gal.get(k)
                mcol = p.gal.get(mk)
                if col is None or mcol is None:
                    return
                att = getattr(col, what)
                if att is None or getattr(mcol, what) is not None:
                    return
                setattr(col, what, None)
                setattr(mcol, what, att)

    def burn_cost(self, q, col, c):
        v = c.value
        if self.complete(col):
            v += 6
        return v + 0.5 * len(col.cards)

    # ----------------------------------------------------------- nu-uh
    def resolve_nuuh(self, attacker, move):
        """Each victim may Nu-uh; attacker may Nu-uh back (chains)."""
        blocked = set()
        for v in self.victims(attacker, move):
            if v is attacker:
                continue
            if not any(c.name == "Nu-uh!" for c in v.hand):
                continue
            loss = self.loss_for(v, attacker, move)
            if not v.bot.use_nuuh(self, v, loss):
                continue
            self.spend_nuuh(v)
            cancelled = True
            # counter chain
            side = [attacker, v]
            i = 0
            while True:
                who = side[i % 2]
                if not any(c.name == "Nu-uh!" for c in who.hand):
                    break
                if not who.bot.use_nuuh(self, who, loss * 0.8):
                    break
                self.spend_nuuh(who)
                cancelled = not cancelled
                i += 1
            if cancelled:
                blocked.add(v.idx)
        return blocked

    def spend_nuuh(self, who):
        c = next(c for c in who.hand if c.name == "Nu-uh!")
        who.hand.remove(c); self.discard.append(c)
        self.log["nuuh"] += 1

    def loss_for(self, v, attacker, move):
        g = self.clone()
        gv = g.players[v.idx]
        before = g.score(gv)
        g.apply(g.players[attacker.idx], self.remap(g, move))
        after = g.score(gv)
        loss = before - after
        if move[0] == "riot":
            loss += 5
        if g.has_won(g.players[attacker.idx]):
            loss += 100
        return loss

    def remap(self, g, move):
        """Map a move's card objects onto a clone (cards are shared objects, so only
        player references matter; moves store indices)."""
        return move

    # ------------------------------------------------------------- turns
    def take_turn(self, p):
        cfg = self.cfg
        for col in p.gal.values():
            col.fresh = 0
        if p.skip:
            mode = p.skip
            p.skip = False
            self.log["turns_skipped"] += 1
            if mode == "skip":
                return
            n = 0
        else:
            n = cfg["draw_empty"] if not p.hand else cfg["draw"]
        if self.round == 1 and p.idx == 0 and cfg.get("first_turn_draw") is not None:
            n = cfg["first_turn_draw"]
        if cfg["catchup_draw"] and n:
            if self.score(p) == min(self.score(q) for q in self.players) and \
                    any(self.score(q) > self.score(p) for q in self.players):
                n += 1
        if cfg["market"]:
            for _ in range(n):
                self.refill_market()
                pick = p.bot.pick_market(self, p) if hasattr(p.bot, "pick_market") else None
                if pick is not None and pick in self.market:
                    self.market.remove(pick); p.hand.append(pick)
                    self.log["market_picks"] += 1
                else:
                    self.draw(p, 1)
            self.refill_market()
        else:
            self.draw(p, n)
        plays = cfg["plays"]
        if self.round == 1 and p.idx == 0 and cfg.get("first_turn_plays") is not None:
            plays = cfg["first_turn_plays"]
        acts = 0
        for _ in range(plays):
            moves = self.legal_moves(p)
            if cfg["max_attacks_per_turn"] is not None and acts >= cfg["max_attacks_per_turn"]:
                moves = [m for m in moves if not (m[1].kind == "action" and m[1].name in ATTACKS)]
            self.log["options"] += len(moves); self.log["decisions"] += 1
            mv = p.bot.choose(self, p, moves)
            if mv is None:
                self.log["passes"] += 1
                break
            blocked = self.resolve_nuuh(p, mv) if mv[0] in ("riot", "fire", "call", "merger", "review") else set()
            self.apply(p, mv, blocked)
            if mv[1].kind == "action" and mv[1].name in ATTACKS:
                acts += 1
            if mv[1].kind == "action":
                vict = [v.idx for v in self.victims(p, mv)]
                self.plays.append((p.idx, mv[1].name, not vict or any(v not in blocked for v in vict)))
            else:
                self.log["art_played"] += 1
            if self.check_end(p):
                return
        while len(p.hand) > cfg["hand_limit"]:
            d = p.bot.discard(self, p)
            p.hand.remove(d); self.discard.append(d)
            self.log["forced_discards"] += 1
        if cfg["blockbuster_mode"] == "accumulate" and p.bbs:
            p.bb_tokens += len(p.bbs) * len(self.completed(p))
        self.check_end(p)

    def check_end(self, p):
        if self.has_won(p):
            self.winner, self.ended_by = p.idx, "win"
            return True
        for q in self.players:
            if self.has_won(q):
                self.winner, self.ended_by = q.idx, "win"
                return True
        return False

    def play(self):
        while self.round < self.cfg["max_rounds"]:
            self.round += 1
            for p in self.players:
                self.take_turn(p)
                if self.winner is not None:
                    self.score_by_round.append([self.score(q) for q in self.players])
                    return self
            sc = [self.score(q) for q in self.players]
            self.score_by_round.append(sc)
            self.prog_by_round.append([(min(len(self.completed(q)), self.cfg["win_sets"]),
                                        min(self.score(q), self.cfg["win_points"])) for q in self.players])
            m = max(sc)
            self.leader_by_round.append([i for i, s in enumerate(sc) if s == m])
        sc = [(self.score(q), len(self.completed(q))) for q in self.players]
        self.winner = sc.index(max(sc))
        self.ended_by = "timeout"
        return self


# =================================================================== bots
class RandomBot:
    name = "Random"

    def __init__(self, rng):
        self.rng = rng

    def choose(self, g, p, moves):
        if not moves or self.rng.random() < 0.15:
            return None
        return self.rng.choice(moves)

    def use_nuuh(self, g, me, loss):
        return self.rng.random() < 0.5

    def discard(self, g, p):
        return self.rng.choice(p.hand)


class Bot:
    """One-ply look-ahead player.  It evaluates every legal play (and passing)
    by simulating it, then scores the position.  Personas change the weights."""

    def __init__(self, rng, name="Smart", hold=0.25, risk=0.15, deny=0.8, attack=1.0, noise=0.4):
        self.rng, self.name = rng, name
        self.hold, self.risk, self.deny, self.attack, self.noise = hold, risk, deny, attack, noise

    def potential(self, g, p):
        cfg = g.cfg
        if g.has_won(p):
            return 1000.0
        s = g.score(p)
        comp = g.completed(p)
        nc = len(comp)
        v = s
        # progress toward the 2-collection requirement
        v += 4 * min(nc, cfg["win_sets"])
        # partial set columns: value of being closer to complete
        in_hand = defaultdict(int)
        for c in p.hand:
            if c.kind == "art":
                in_hand[c.name] += 1
        inst_marked = sum(1 for c in p.hand if c.kind == "art" and c.inst)
        for col in p.gal.values():
            if col.kind == "inst" and not g.complete(col):
                arts = sum(1 for c in col.cards if c.kind == "art")
                v += 1.5 + 1.5 * arts + (1.0 if inst_marked else 0)
            if col.kind == "set" and not g.complete(col):
                have = len(col.cards) + in_hand[col.key]
                frac = min(1.0, have / g.size[col.key])
                v += 4 * frac * frac
            exposed = 0 if col.seal is not None else sum(c.value for c in col.cards)
            v -= self.risk * exposed
        # hand potential (safe but scores nothing)
        for c in p.hand:
            if c.kind == "art":
                v += self.hold * (c.value + (1.5 if c.name in p.gal else 0))
            elif c.name == "Nu-uh!":
                v += 2.0
            else:
                v += 1.0
        if cfg["blockbuster_mode"] == "accumulate":
            v += len(p.bbs) * max(nc, 0.7) * 2.5
        else:
            v += len(p.bbs) * max(0.0, 1.2 - 0.6 * nc)  # future sets it will pay for
        if p.skip:
            v -= 4
        # closing in on 21
        v += 0.15 * min(s, cfg["win_points"]) if nc >= cfg["win_sets"] else 0
        return v

    def utility(self, g, me):
        mine = self.potential(g, g.players[me])
        others = [self.potential(g, q) for q in g.players if q.idx != me]
        if not others:
            return mine
        return mine - self.deny * max(others) - (1 - self.deny) * (sum(others) / len(others))

    def choose(self, g, p, moves):
        if not moves:
            return None
        base = self.utility(g, p.idx)
        best, bv = None, base + 0.01
        for mv in moves:
            c = g.clone()
            cp = c.players[p.idx]
            c.apply(cp, mv)
            u = self.utility(c, p.idx)
            if mv[1].kind == "action" and mv[1].name in ATTACKS:
                # chance it gets Nu-uh'd
                vict = g.victims(p, mv)
                if any(any(x.name == "Nu-uh!" for x in v.hand) for v in vict if v is not p):
                    u = base + (u - base) * 0.6
                u += (self.attack - 1) * 2
            u += self.rng.random() * self.noise
            if u > bv:
                best, bv = mv, u
        return best

    def use_nuuh(self, g, me, loss):
        return loss >= 3

    def pick_market(self, g, p):
        """Take a face-up card if it beats a blind draw (value of a blind draw ~ 1.2)."""
        best, bv = None, 1.6
        for c in g.market:
            if c.kind == "art":
                col = p.gal.get(c.name)
                have = (len(col.cards) if col else 0) + sum(1 for x in p.hand if x.name == c.name)
                need = g.size[c.name] - have
                v = c.value * 0.4 + have * 1.2 + (4 if need == 1 else 0)
                # hate-draft: an opponent needs exactly this
                for q in g.opps(p):
                    qc = q.gal.get(c.name)
                    if qc and qc.seal is None and g.size[c.name] - len(qc.cards) == 1:
                        v += 2.5 * self.deny
            else:
                v = {"Nu-uh!": 2.2, "Artist's Call": 2.4, "Artist's Seal": 1.5, "Blockbuster Show": 1.2,
                     "Permit": 1.3, "Installation": 1.2}.get(c.name, 1.0)
            if v > bv:
                best, bv = c, v
        return best

    def discard(self, g, p):
        def keep(c):
            if c.kind == "action":
                return {"Nu-uh!": 8, "Artist's Call": 7, "Artist's Seal": 6, "Blockbuster Show": 6,
                        "Permit": 5, "Board Review": 4, "Corporate Merger": 4, "Installation": 3,
                        "Fire at the Warehouse": 3, "Start a Riot": 3}[c.name]
            return c.value + (3 if c.name in p.gal else 0) + sum(1 for x in p.hand if x.name == c.name)
        return min(p.hand, key=keep)


PERSONAS = {
    "Smart": dict(hold=0.25, risk=0.15, deny=0.8, attack=1.0),
    "Builder": dict(hold=0.1, risk=0.05, deny=0.3, attack=0.0),
    "Raider": dict(hold=0.25, risk=0.15, deny=1.0, attack=2.5),
    "Hoarder": dict(hold=0.8, risk=0.5, deny=0.6, attack=1.0),
    "NoGangUp": dict(hold=0.25, risk=0.15, deny=0.0, attack=1.0),
    "Peaceful": dict(hold=0.25, risk=0.15, deny=0.0, attack=-20.0),
}


def make_bot(name, rng):
    if name == "Random":
        return RandomBot(rng)
    return Bot(rng, name=name, **PERSONAS[name])


def make_cfg(**ov):
    cfg = deepcopy(BASE)
    for k, v in ov.items():
        if k == "actions":
            cfg["actions"].update(v)
            cfg["actions"] = {a: n for a, n in cfg["actions"].items() if n > 0}
        else:
            cfg[k] = v
    return cfg
