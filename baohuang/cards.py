# Copyright (c) 2027 xb (BaoHuangAI)
# SPDX-License-Identifier: LicenseRef-MITNC-1.0

"""Physical cards for the table, rank tuples for the policy."""
from collections import Counter
from itertools import product

RANKS = "3 4 5 6 7 8 9 10 J Q K A 2 小王 大王 皇牌 侍卫牌".split()
SUITS = ("♣", "♦", "♥", "♠", "")
ACE, TWO, SMALL, BIG, CROWN, GUARD = range(11, 17)
# 0..204 are dealt. During the call one ordinary card is replaced by 205.
FACES = ([(0, i % 4) for i in range(5)]
         + [(k, s) for k in range(1, 13) for _ in range(4) for s in range(4)]
         + [(SMALL, 4)] * 4 + [(BIG, 4)] * 3 + [(CROWN, 4), (GUARD, 4)])
POWER = (*range(15), BIG, 15)


def label(face):
    rank, suit = face
    return SUITS[suit] + RANKS[rank]


def ranks(ids):
    return tuple(sorted(FACES[i][0] for i in ids))


def realize(hand, move):
    """Choose a reproducible physical copy of each requested rank."""
    needed = Counter(move)
    chosen = []
    for i in sorted(hand):
        k = FACES[i][0]
        if needed[k]:
            needed[k] -= 1
            chosen.append(i)
    if len(chosen) != len(move):
        raise ValueError("手牌不足")
    return chosen


def _covers(target, twos):
    # Remove the covered big jokers / guard, then compare sorted singles.
    power = sorted(POWER[k] for k in target)
    for b in range(power.count(BIG) + 1):
        for g in range(power.count(15) + 1):
            cost = 3 * b + 5 * g
            if cost <= twos:
                left = power.copy()
                for _ in range(b):
                    left.remove(BIG)
                if g:
                    left.remove(15)
                yield cost, left


def legal_moves(held, target=()):
    """All non-pass moves as sorted rank tuples. Both inputs are rank IDs."""
    if not held:
        return []
    if len(held) == 1 and 0 in held:
        return [] if target else [(0,)]
    counts = Counter(held)
    flowers = [tuple(k for k, n in enumerate(group, SMALL) for _ in range(n))
               for group in product(*(range(counts[k] + 1) for k in range(SMALL, GUARD + 1)))]
    found = set()
    for cost, goal in _covers(target, counts[TWO]):
        for special in flowers:
            need = len(goal) - len(special) if target else None
            if need is not None and need < 0:
                continue
            # A residual play may contain at most one ordinary rank.
            if need in (None, 0) and (special or cost):
                if all(POWER[a] > b for a, b in zip(special, goal)):
                    found.add((TWO,) * cost + special)
            if need == 0:
                continue
            for k in range(1, TWO + 1):
                limit = counts[k] - (cost if k == TWO else 0)
                if not limit or (target and (need > limit or k <= goal[need - 1])):
                    continue
                if target and not all(POWER[a] > b for a, b in zip(special, goal[need:])):
                    continue
                for n in ([need] if target else range(1, limit + 1)):
                    found.add((k,) * n + (TWO,) * cost + special)
    # Lexicographic rank counts give identical tie breaking across platforms.
    return sorted(found, key=lambda m: tuple(m.count(k) for k in range(17)))


class Dealer:
    """SplitMix64 and Fisher–Yates, with explicit 64-bit overflow."""
    MASK = (1 << 64) - 1

    def __init__(self, seed):
        self.state = seed & self.MASK

    def below(self, n):
        while True:
            self.state = z = (self.state + 0x9E3779B97F4A7C15) & self.MASK
            z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & self.MASK
            z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & self.MASK
            z ^= z >> 31
            if z >= (1 << 64) % n:
                return z % n

    def shuffle(self, items):
        for i in range(len(items) - 1, 0, -1):
            j = self.below(i + 1)
            items[j], items[i] = items[i], items[j]

    def choose(self, items):
        return sorted(items)[self.below(len(items))]

    def deal(self):
        deck = list(range(205))
        self.shuffle(deck)
        first = self.below(5)
        return [set(deck[(s - first) % 5::5]) for s in range(5)]
