# Copyright (c) 2027 xb (BaoHuangAI)
# SPDX-License-Identifier: LicenseRef-MITNC-1.0

"""Run one offline example, or provide a position as JSON."""
import argparse
import json
from pathlib import Path

import torch

from baohuang_ai import rank_moves, role_of


def main():
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description="给明保局面中的合法出法排序。")
    parser.add_argument("position", type=Path, nargs="?", help="局面 JSON 文件")
    parser.add_argument("--model", choices=("v42", "v72-series"), default="v72-series")
    parser.add_argument("--top", type=int, default=5, help="最多列出几种出法")
    args = parser.parse_args()
    if args.top < 1:
        parser.error("--top 至少为 1")
    torch.set_num_threads(1)
    default = "tribute.json" if args.model == "v72-series" else "opening.json"
    source = args.position or here / "examples" / default
    try:
        pos = json.loads(source.read_text(encoding="utf-8-sig"))
        ranked = rank_moves(pos, args.model)
    except (OSError, ValueError, TypeError, KeyError, IndexError, RuntimeError) as exc:
        parser.error(str(exc))
    name = {"E": "皇帝", "G": "侍卫", "R": "反贼"}[role_of(pos)]
    table = pos["history"][-1]["table"]
    print(f"{args.model}  ·  {name}（座位 {pos['viewer']}）  ·  共 {len(ranked)} 种候选")
    print("手牌  " + " ".join(pos["hand"]))
    print("桌面  " + (" ".join(table) if table else "本家领出"))
    print("\n策略概率     出法")
    for row in ranked[:args.top]:
        print(f"{row['probability']:8.2%}     {' '.join(row['cards']) or '过牌'}")
    print("\n概率按全部候选归一化，表示模型偏好，不能用来估算胜率。")


if __name__ == "__main__":
    main()
