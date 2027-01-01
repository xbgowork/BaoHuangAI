# Copyright (c) 2027 xb (BaoHuangAI)
# SPDX-License-Identifier: LicenseRef-MITNC-1.0

"""Encode the active seat's observation. Legal actions must be supplied by the caller."""
from __future__ import annotations

import numpy as np

RANKS = "3 4 5 6 7 8 9 10 J Q K A 2 小王 大王 皇牌 侍卫牌".split()
FACES = "A 2 小王 大王".split()
EVENTS = ["start", "play", "pass", "clear", "rank", "men", "finish"]
TRANSFERS = ["buy", "men", "la", "yield"]
IND = np.array([1] + [16]*12 + [4, 3, 1, 1], np.float32)
ALL = np.array([5] + [16]*12 + [4, 3, 1, 1], np.float32)


def one(index, width):
    vec = np.zeros(width, np.float32)
    if not 0 <= index < width:
        raise ValueError("分类编号越界")
    vec[index] = 1
    return vec


def cards(names):
    if not isinstance(names, list) or any(k not in RANKS for k in names):
        raise ValueError("牌面应为点数字符串数组，空数组表示没有牌")
    return np.bincount([RANKS.index(k) for k in names], minlength=17).astype(np.float32)


def role_of(pos):
    seats = (pos["viewer"], pos["emperor"], pos["guard"])
    if any(type(s) is not int or s not in range(5) for s in seats) or seats[1] == seats[2]:
        raise ValueError("请检查明保座位")
    return "E" if seats[0] == seats[1] else "G" if seats[0] == seats[2] else "R"


def opening(pos, order):
    facts = np.asarray(pos["known"], dtype=np.float32)
    if facts.shape != (4, 8) or not np.isfinite(facts).all() or np.any(facts < 0):
        raise ValueError("known 应为另外四家的四个下限和四个确定标记")
    if (np.any(facts != np.floor(facts)) or np.any(facts[:, :4] > IND[11:15])
            or not np.isin(facts[:, 4:], [0, 1]).all()):
        raise ValueError("公开持有信息超出范围")
    log = np.zeros((20, 24), np.float32)
    if len(pos["transfers"]) > len(log):
        raise ValueError("模型最多接受 20 项开局记录")
    for row, t in zip(log, pos["transfers"]):
        row[order.index(t["from"])] = 1
        if t["to"] is not None:
            row[5 + order.index(t["to"])] = 1
        row[10 + TRANSFERS.index(t["kind"])] = 1
        if t["card"] is not None:
            row[14 + FACES.index(t["card"])] = 1
        packet = t.get("packet", [0, 0])
        if len(packet) != 2 or any(type(n) is not int or not 0 <= n <= 16 for n in packet):
            raise ValueError("packet 应为 A 和 2 的张数")
        row[18:20] = packet
        if t.get("suit") is not None:
            row[20 + ["C", "D", "H", "S"].index(t["suit"])] = 1
    return np.concatenate([facts.ravel(), log.ravel()])


def encode(pos, series):
    """Return one state, N candidate rows and T event rows, all float32."""
    role_of(pos)
    viewer = pos["viewer"]
    order = [(viewer - i) % 5 for i in range(5)]
    own = cards(pos["hand"])
    if not own.any() or np.any(own > IND):
        raise ValueError("请检查本家手牌张数")
    royal = {pos["emperor"], pos["guard"]}
    if not pos["history"] or pos["history"][0]["kind"] != "start":
        raise ValueError("请从开局事件开始提供牌史")

    def relative(seat):
        if seat is not None and (type(seat) is not int or seat not in order):
            raise ValueError("事件中的座位应为 0 至 4 或 null")
        return 5 if seat is None else order.index(seat)

    def relation(seat):
        if seat is None:
            return 3
        if seat == viewer:
            return 0
        return 1 if (seat in royal) == (viewer in royal) else 2

    def place(rank):
        if rank is not None and (type(rank) is not int or not 1 <= rank <= 5):
            raise ValueError("名次应为 1 至 5 或 null")
        return one(5 if rank is None else rank - 1, 6)

    played = np.zeros((5, 17), np.float32)
    trapped = np.zeros(5, np.float32)
    memory = np.zeros((5, 17, 4), np.float32)
    progress = np.zeros(7, np.float32)
    recent = np.zeros((7, 22), np.float32)
    events = []
    target = None
    for step, ev in enumerate(pos["history"], 1):
        kind, seat = ev["kind"], ev["actor"]
        who = relative(seat)
        move = cards(ev["cards"])
        if kind == "finish" or (step > 1 and kind == "start"):
            raise ValueError("只接受一局尚未结束的牌史")
        if kind in ("play", "pass", "men", "rank") and seat is None:
            raise ValueError("事件缺少行动座位")
        if (kind == "play" and not move.any()) or (kind == "pass" and move.any()):
            raise ValueError("出牌与过牌的记录不符")
        if any(len(ev[k]) != 5 for k in ("sizes", "ranks", "passed")):
            raise ValueError("请按座位顺序提供五家的张数、名次与过牌标志")
        if any(type(n) is not int or not 0 <= n <= 64 for n in ev["sizes"]):
            raise ValueError("各家余牌张数无效")
        if any(type(b) is not bool for b in ev["passed"]):
            raise ValueError("过牌标志应为布尔值")
        if kind == "play":
            played[seat] += move
        if kind in ("play", "pass"):
            # Read the pre-clear target for a pass that closes a trick.
            if kind == "play":
                col = int(target is not None)
                target = move / IND
            elif target is not None:
                col = 2
            else:
                raise ValueError("过牌前没有可跟的目标")
            active = target > 0
            memory[who, active, col] = target[active]
            memory[who, active, 3] = step
            recent[1:] = recent[:-1].copy()
            recent[0] = 0
            recent[0, who] = (1, 0.5, -1)[col]
            recent[0, 5:] = target
        if kind == "clear":
            target = None
        if kind == "men":
            victim = ev["other"]
            if relative(victim) == 5 or victim == seat:
                raise ValueError("请检查被闷座位")
            trapped[victim] = 1
            if (victim in royal) != (seat in royal):
                progress[who] += 1
                if progress[who] == 2:
                    progress[5 + int(relation(seat) == 2)] = 1
        ranks = ev["ranks"]
        sizes = np.asarray(ev["sizes"], dtype=np.float32)[order]
        alive = np.array([ranks[i] is None for i in order], dtype=np.float32)
        places = np.concatenate([place(ranks[i]) for i in order])
        passed = np.asarray(ev["passed"], dtype=np.float32)[order]
        table, leader = cards(ev["table"]), ev["leader"]
        on_table = one(int(leader is not None), 2)
        totals = played.sum(0)
        events.append(np.concatenate([
            one(EVENTS.index(kind), 7), one(who, 6), one(relative(ev["other"]), 6),
            move / IND, place(ev["rank"]), sizes / 64, alive, places, passed,
            table / IND, one(relative(leader), 6),
            np.zeros(17, np.float32) if seat is None else played[seat] / IND,
            totals / ALL, one(relation(seat), 4), on_table,
        ]))

    called = RANKS.index(pos["called"])
    if not 1 <= called <= 11:
        raise ValueError("叫保牌点数须在 4 至 A 之间")
    if not alive[0] or (leader is None) != (not table.any()):
        raise ValueError("请检查本家是否仍在场和桌面牌的归属")
    outside = ALL - one(called, 17) - totals - own
    if np.any(outside < 0) or sizes[0] != own.sum() or sizes[1:].sum() != outside.sum():
        raise ValueError("手牌、已出牌和剩余张数不一致")
    roles = [0 if i == pos["emperor"] else 1 if i == pos["guard"] else 2 for i in order]
    state = np.concatenate([
        own / IND, [own.sum()/64, np.count_nonzero(own)/17],
        *[one(r, 3) for r in roles], *[one(relation(i), 3) for i in order],
        sizes/64, alive, places, trapped[order], passed, (played[order]/IND).ravel(),
        on_table, table/IND, [table.sum()/64], totals/ALL, [totals.sum()/64],
        outside/ALL, [outside.sum()/64], one(relative(leader), 6), one(0, 6),
        one(called-1, 11), one(relation(leader), 4),
    ]).astype(np.float32)
    if not pos["actions"]:
        raise ValueError("请提供所有合法候选")
    moves = np.stack([cards(c) for c in pos["actions"]])
    left = own - moves
    if np.any(left < 0) or len(np.unique(moves, axis=0)) != len(moves):
        raise ValueError("候选重复或使用了手中没有的牌")
    n = moves.sum(1)
    if leader is None and np.any(n == 0):
        raise ValueError("领牌时不能过牌")
    remaining = left.sum(1)
    actions = np.column_stack([
        moves/IND, n == 0, left/IND, remaining/64, np.count_nonzero(left, axis=1)/17,
        n/41, (n > 0) & (remaining == 0),
        (moves[:, 1:13].sum(1) > 0) & (moves[:, 13:].sum(1) > 0),
        (moves > 0) & (left == 0), (moves > 0) & (left > 0),
        np.full(len(moves), leader is None), moves[:, 13:].sum(1)/9,
    ]).astype(np.float32)
    if series:
        last = memory[:, :, 3]
        last[:] = (last > 0) * (16 / (16 + len(events) - last))
        state = np.concatenate([state, memory.ravel(), progress, recent.ravel(), opening(pos, order)])
        victim = leader is not None and bool(alive[relative(leader)]) and sizes[relative(leader)] == 1
        enemy = int(victim and relation(leader) == 2)
        ally = int(victim and relation(leader) == 1)
        clear = not any(alive[i] and not passed[i] and order[i] != leader for i in range(1, 5))
        actions = np.column_stack([
            actions, (n > 0) * (enemy-ally),
            (n > 0) * enemy * (progress[0] == 1) * (1-progress[5]),
            (remaining == 1) * left[:, 0], (n == 0) * clear,
        ]).astype(np.float32)
    return state[None], actions, np.stack(events)
