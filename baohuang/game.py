# Copyright (c) 2027 xb (BaoHuangAI)
# SPDX-License-Identifier: LicenseRef-MITNC-1.0

"""One fully playable deal. Seats run 0..4, finishing places run 1..5."""
from collections import Counter

from .cards import ACE, TWO, SMALL, BIG, FACES, RANKS, Dealer, ranks, legal_moves, realize
from .ledger import Ledger

SEATS = range(5)


def tribute_plan(previous):
    """Return (victim/attacker pairs, payers, recipients) for the next deal."""
    if not previous or previous["winner"] == "draw":
        return [], [], []
    men = previous["men"].copy()
    if previous["winner"] == "tie":
        return men, [], []
    e, g = previous["emperor"], previous["guard"]
    royal = [e, g, e] * 2
    rebels = [s for s in SEATS if s not in (e, g)]
    if previous["winner"] == "royal":
        return men, rebels * 2, royal
    return men, royal, sorted(rebels, key=previous["ranks"].__getitem__) * 2


def _faces(ids):
    return sorted(FACES[i] for i in ids)


def _names(move):
    return [RANKS[k] for k in move]


class Game:
    def __init__(self, seed, previous=None):
        self.seed = seed
        self._rng = Dealer(seed)
        self.hands = self._rng.deal()
        self.ledger = Ledger()
        self.events = []     # Table log with visible faces, including opening.
        self.history = []    # Post-action observations for the policy.
        self.phase = "crown"
        self.actor = next(s for s in SEATS if 204 in self.hands[s])
        self.packet = [204]
        self.decision = 1
        self.emperor = self.guard = self.called = None
        self.leader = None
        self.table = []
        self.passed = [False] * 5
        self.places = [None] * 5
        self.men = []
        self.result = None
        self._moves = None
        self._buy_threes()
        men, payers, receivers = tribute_plan(previous)
        for payer, receiver in men:
            self._pay("men", payer, receiver)
        paid = 0
        for payer in payers:
            if self._pay("la", payer, receivers[paid]):
                paid += 1

    @property
    def sizes(self):
        return list(map(len, self.hands))

    def _log(self, kind, actor, other=None, faces=(), rank=None, **extra):
        self.events.append(dict(kind=kind, actor=actor, other=other, faces=list(faces),
                                rank=rank, **extra))

    def _choose(self, seat, priorities, exclude=()):
        for k in priorities:
            choices = [i for i in self.hands[seat] if FACES[i][0] == k and i not in exclude]
            if choices:
                return self._rng.choose(choices)
        return None

    def _move(self, i, source, dest):
        self.hands[source].remove(i)
        self.hands[dest].add(i)

    def _buy_threes(self):
        threes = [sum(i < 5 for i in h) for h in self.hands]
        buyers = [s for s in SEATS if not threes[s]]
        self._rng.shuffle(buyers)
        for s in buyers:
            donor = self._rng.choose([i for i in SEATS if threes[i] > 1])
            three = self._choose(donor, [0])
            payment = self._choose(s, [TWO])
            self._move(three, donor, s)
            threes[donor] -= 1
            if payment is not None:
                self._move(payment, s, donor)
            face = FACES[payment] if payment is not None else None
            self._log("buy", s, donor, [FACES[three]], payment=face)
            self.ledger.record("buy", s, donor, face)

    def _pay(self, kind, s, dest):
        i = self._choose(s, [BIG, SMALL, TWO] if kind == "men" else [TWO])
        if i is not None:
            self._move(i, s, dest)
        elif kind == "la":
            dest = None
        face = FACES[i] if i is not None else None
        self._log(kind + "_tribute", s, dest, [face] if face else [])
        self.ledger.record(kind, s, dest, face)
        return face is not None

    def opening_options(self):
        if self.phase not in ("crown", "call"):
            return []
        counts = Counter(FACES[i] for i in self.hands[self.actor])
        calls = sorted(f for f, n in counts.items() if 1 <= f[0] <= ACE and n == 3)
        if self.phase == "call":
            return calls
        return ["yield", "ascend"] if calls else ["yield"]

    def open(self, index=None):
        """Choose a listed opening option. By default ascend if possible, then call first."""
        options = self.opening_options()
        if index is None:
            index = int("ascend" in options)
        if type(index) is not int or not 0 <= index < len(options):
            raise ValueError("当前不能这样定皇或叫保")
        action = options[index]
        s = self.actor
        if action == "yield":
            if self.decision == 10:
                self._log("draw", s)
                self._finish("draw")
                return
            dest = (s + 1) % 5
            added = self._choose(s, [TWO, ACE], self.packet) if self.decision > 1 else None
            if added is not None:
                self.packet.append(added)
            for i in self.packet:
                self._move(i, s, dest)
            face = FACES[added] if added is not None else None
            packet = _faces(self.packet)
            self.ledger.record("yield", s, dest, face, packet)
            self._log("yield", s, dest, packet, added=face)
            self.actor = dest
            self.decision += 1
        elif action == "ascend":
            self.emperor = s
            self.phase = "call"
            self._log("ascend", s)
        else:
            self.called = action
            guard, source = next((p, i) for p in SEATS if p != s
                                 for i in self.hands[p] if FACES[i] == action)
            self.guard = guard
            self.hands[guard].remove(source)
            self.hands[guard].add(205)
            self.ledger.spent(guard, action)
            self._log("call", s, faces=[action] * 3)
            self._log("declare", guard, faces=[FACES[205]])
            self.phase = "play"
            self._record([dict(kind="start", actor=None, other=None, faces=[], rank=None)])

    def moves(self):
        """All legal actions in policy order. The empty tuple means pass."""
        if self.phase != "play":
            return ()
        if self._moves is None:
            choices = legal_moves(ranks(self.hands[self.actor]), ranks(self.table))
            if self.table:
                choices.append(())
            self._moves = tuple(choices)
        return self._moves

    def position(self):
        """Public model input, with only the acting seat's own hand."""
        if self.phase != "play":
            raise ValueError("当前不在出牌阶段")
        known, transfers = self.ledger.observe(self.actor)
        return dict(viewer=self.actor, emperor=self.emperor, guard=self.guard,
                    called=RANKS[self.called[0]], hand=_names(ranks(self.hands[self.actor])),
                    actions=[_names(m) for m in self.moves()], history=self.history.copy(),
                    known=known, transfers=transfers)

    def _record(self, events):
        context = dict(sizes=self.sizes, ranks=self.places.copy(), passed=self.passed.copy(),
                       table=_names(ranks(self.table)), leader=self.leader)
        for ev in events:
            self.history.append(dict(kind=ev["kind"], actor=ev["actor"], other=ev["other"],
                                     cards=[RANKS[k] for k, _ in ev["faces"]], rank=ev["rank"],
                                     **context))
            if ev["kind"] == "men":
                self.history.append(dict(kind="rank", actor=ev["other"], other=None,
                                         cards=[], rank=ev["rank"], **context))

    def _next(self, seat):
        return next((seat - i) % 5 for i in range(1, 6) if self.places[(seat - i) % 5] is None)

    def _place(self, seat, last=False):
        order = range(5, 0, -1) if last else range(1, 6)
        self.places[seat] = next(n for n in order if n not in self.places)

    def _finish(self, winner):
        self.result = dict(winner=winner, emperor=self.emperor, guard=self.guard,
                           ranks=self.places.copy(), men=self.men.copy(),
                           scores=[3 - n if n else 0 for n in self.places])
        self.phase, self.actor = "done", None
        self.passed = [False] * 5

    def step(self, index):
        options = self.moves()
        if type(index) is not int or not 0 <= index < len(options):
            raise ValueError("无效的出牌编号")
        self.play(realize(self.hands[self.actor], options[index]))

    def play(self, ids):
        """Play physical card IDs, or [] to pass. Validate before mutating."""
        if (self.phase != "play" or not isinstance(ids, (list, tuple))
                or any(type(i) is not int or i not in self.hands[self.actor] for i in ids)
                or len(set(ids)) != len(ids) or ranks(ids) not in self.moves()):
            raise ValueError("请按规则选择手里的牌，领出时不能过牌")
        begin = len(self.events)
        self._moves = None
        s = self.actor
        if ids:
            self._put(s, ids)
        else:
            self._log("pass", s)
            self.passed[s] = True
            if all(self.places[p] or p == self.leader or self.passed[p] for p in SEATS):
                self.actor = self._next(self.leader) if self.places[self.leader] else self.leader
                self.table, self.leader, self.passed = [], None, [False] * 5
                self._log("clear", self.actor)
            else:
                self.actor = self._next(s)
        self._record(self.events[begin:])

    def _put(self, s, ids):
        self.hands[s].difference_update(ids)
        for i in ids:
            self.ledger.spent(s, FACES[i])
        self._log("play", s, faces=_faces(ids))
        old = self.leader
        if old is not None and not self.places[old] and ranks(self.hands[old]) == (0,):
            self._place(old, last=True)
            self.men.append((old, s))
            self._log("men", s, old, _faces(self.hands[old]), self.places[old])
        if not self.hands[s]:
            self._place(s)
            self._log("rank", s, rank=self.places[s])
        self.table, self.leader, self.passed = list(ids), s, [False] * 5
        if self.places.count(None) == 1:
            last = self.places.index(None)
            self._place(last)
            self._log("rank", last, rank=self.places[last])
            points = 6 - self.places[self.emperor] - self.places[self.guard]
            self._finish("royal" if points > 0 else "rebel" if points < 0 else "tie")
            self._log("finish", None)
        else:
            self.actor = self._next(s)
