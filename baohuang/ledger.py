# Copyright (c) 2027 xb (BaoHuangAI)
# SPDX-License-Identifier: LicenseRef-MITNC-1.0

"""Suit-aware lower bounds derived exclusively from public actions."""
from collections import Counter

from .cards import ACE, TWO, SMALL, BIG, RANKS


class Ledger:
    def __init__(self):
        self.counts = [Counter() for _ in range(5)]
        self.exact = [[0] * 4 for _ in range(5)]
        self.records = []
        self.first_yield = True

    def spent(self, seat, face):
        if self.counts[seat][face]:
            self.counts[seat][face] -= 1

    def _none_left(self, seat, rank):
        self.exact[seat][rank - ACE] = 1
        for face in self.counts[seat]:
            if face[0] == rank:
                self.counts[seat][face] = 0

    def record(self, kind, actor, other, face, packet=()):
        """For a purchase, face is the payment. For a yield it is the new attachment."""
        k, suit = face if face else (None, 4)
        self.records.append(dict(kind=kind, **{"from": actor, "to": other},
                                 card=RANKS[k] if face else None,
                                 suit="CDHS"[suit] if suit < 4 else None,
                                 packet=[sum(f[0] == r for f in packet) for r in (ACE, TWO)]))
        moved = packet if kind == "yield" else ([face] if face else [])
        for f in moved:
            if ACE <= f[0] <= BIG:
                self.spent(actor, f)
                self.counts[other][f] += 1
        if kind == "yield":
            if not self.first_yield:
                if k != TWO:
                    self._none_left(actor, TWO)
                if not face:
                    self._none_left(actor, ACE)
            self.first_yield = False
        else:
            if kind == "men":
                if k != BIG:
                    self._none_left(actor, BIG)
                if k not in (SMALL, BIG):
                    self._none_left(actor, SMALL)
            if not face:
                self._none_left(actor, TWO)

    def observe(self, viewer):
        known = []
        for i in range(1, 5):
            s = (viewer - i) % 5
            known.append([sum(n for (r, _), n in self.counts[s].items() if r == k)
                          for k in range(ACE, BIG + 1)] + self.exact[s])
        records = self.records.copy()
        while len(records) > 20:
            del records[next(i for i, r in enumerate(records) if r["kind"] == "yield")]
        return known, records
