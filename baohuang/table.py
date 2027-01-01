# Copyright (c) 2027 xb (BaoHuangAI)
# SPDX-License-Identifier: LicenseRef-MITNC-1.0

"""Local match controller and the public view shared with the browser."""
from random import SystemRandom

from .cards import FACES, RANKS, label, realize
from .game import Game

MODELS = ("v72-series", "v42")


def recommendations(game, model):
    if len(game.moves()) == 1:
        return [dict(index=0, cards=[RANKS[k] for k in game.moves()[0]], probability=1.0)]
    from baohuang_ai import rank_moves
    return rank_moves(game.position(), model)


def advance(game, model):
    if game.phase == "play":
        game.step(recommendations(game, model)[0]["index"])
    elif game.phase != "done":
        game.open()
    else:
        raise ValueError("本局已经结束")


def public_event(e):
    item = {k: e[k] for k in ("kind", "actor", "other", "rank")}
    item["cards"] = [label(f) for f in reversed(e["faces"])]
    for k in ("payment", "added"):
        if e.get(k):
            item[k] = label(e[k])
    return item


def opening_label(option):
    if option == "ascend":
        return "登基"
    if option == "yield":
        return "让位"
    return "叫保 " + label(option)


class Match:
    """A single private table. Commands with an old revision cannot act twice."""
    def __init__(self, seed=None):
        self.revision = 0
        self._start("v72-series", 1, False, seed)

    def _start(self, model, deals, watch, seed=None):
        if (model not in MODELS or type(deals) is not int or deals not in (1, 5)
                or type(watch) is not bool):
            raise ValueError("请选择对局模式、局数和模型")
        self.model, self.deals, self.watch = model, deals, watch
        self.results = []
        self.archive = []
        self._deal(seed)

    def _deal(self, seed=None):
        previous = self.results[-1] if self.results else None
        self.game = Game(SystemRandom().getrandbits(64) if seed is None else seed, previous)
        self.number = len(self.results) + 1
        self._tips = None

    def hints(self):
        g = self.game
        if self.watch or g.actor != 0 or g.phase != "play":
            raise ValueError("轮到你出牌时可以查看建议")
        if self._tips is None:
            self._tips = [dict(cards=row["cards"], probability=row["probability"],
                               ids=realize(g.hands[0], g.moves()[row["index"]]))
                          for row in recommendations(g, self.model)[:4]]
        return self._tips

    def command(self, request):
        if type(request.get("revision")) is not int or request["revision"] != self.revision:
            raise ValueError("牌桌已更新，请刷新页面")
        op = request.get("op")
        g = self.game
        if op == "new":
            self._start(request.get("model"), request.get("deals"), request.get("watch"))
        elif op == "next":
            if not g.result or self.number >= self.deals:
                raise ValueError("当前不能开始下一局")
            self.archive.append([public_event(e) for e in g.events])
            self._deal()
        elif op == "hints":
            return {"tips": self.hints(), "revision": self.revision}
        else:
            if g.result:
                raise ValueError("本局已经结束")
            if op == "bot":
                advance(g, self.model)
            elif self.watch or g.actor != 0:
                raise ValueError("请等到自己的回合")
            elif op == "open" and type(request.get("index")) is int:
                g.open(request["index"])
            elif op == "play":
                g.play(request.get("cards"))
            else:
                raise ValueError("无效操作")
            self._tips = None
            if g.result:
                self.results.append(g.result)
        self.revision += 1
        return self.view()

    def view(self):
        g = self.game
        human = not self.watch and g.actor == 0
        hand = sorted(g.hands[0], key=lambda i: (FACES[i][0], -FACES[i][1], -i), reverse=True)
        return dict(revision=self.revision, model=self.model, deals=self.deals, watch=self.watch,
                    number=self.number, results=self.results.copy(), phase=g.phase, actor=g.actor,
                    emperor=g.emperor, guard=g.guard, called=label(g.called) if g.called else None,
                    leader=g.leader, sizes=g.sizes, ranks=g.places.copy(), passed=g.passed.copy(),
                    board=[label(f) for f in sorted((FACES[i] for i in g.table), reverse=True)],
                    hand=[dict(id=i, rank=FACES[i][0], name=label(FACES[i])) for i in hand],
                    opening=[opening_label(a) for a in g.opening_options()] if human else [],
                    moves=g.moves() if human else [], events=[public_event(e) for e in g.events])
