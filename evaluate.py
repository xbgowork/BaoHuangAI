# Copyright (c) 2027 xb (BaoHuangAI)
# SPDX-License-Identifier: LicenseRef-MITNC-1.0

"""Small, reproducible, side-swapped single-deal matches on CPU."""
import argparse
from collections import Counter

import torch

from baohuang import Game
from baohuang.table import MODELS, advance


def duel(seed, royal, rebel):
    game = Game(seed)
    while not game.result:
        side = royal if game.actor in (game.emperor, game.guard) else rebel
        advance(game, side)
    return game.result["winner"]


def summary(tally):
    w, l = tally["win"], tally["loss"]
    rate = f"{w / (w + l):.2%}" if w + l else "无胜负局"
    return f"{w} 胜  {l} 负  {tally['tie']} 平  {tally['draw']} 流局    去平胜率 {rate}"


def main():
    parser = argparse.ArgumentParser(description="明保单局换边评测，每副牌打两局。")
    parser.add_argument("--pairs", type=int, default=1, help="发牌副数，默认 1")
    parser.add_argument("--seed", type=int, default=42, help="第一副牌的种子")
    parser.add_argument("--a", choices=MODELS, default=MODELS[0])
    parser.add_argument("--b", choices=MODELS, default=MODELS[1])
    args = parser.parse_args()
    if args.pairs < 1:
        parser.error("--pairs 至少为 1")
    torch.set_num_threads(1)
    royal, rebel = Counter(), Counter()
    print(f"A = {args.a}  B = {args.b}    {args.pairs} 副 / {2*args.pairs} 局，以下从 A 的角度统计。")
    for i in range(args.pairs):
        seed = args.seed + i
        for is_royal, tally, first, second in [(True, royal, args.a, args.b), (False, rebel, args.b, args.a)]:
            winner = duel(seed, first, second)
            outcome = (winner if winner in ("tie", "draw") else
                       "win" if (winner == "royal") == is_royal else "loss")
            tally[outcome] += 1
        print(f"完成 {i+1}/{args.pairs} 副    {summary(royal + rebel)}", flush=True)
    print("A 执皇保   " + summary(royal))
    print("A 执反贼   " + summary(rebel))
    print("合计       " + summary(royal + rebel))
    print("去平胜率只统计分出胜负的局。少量对局用于验证流程，不能据此判断模型强弱。")


if __name__ == "__main__":
    main()
