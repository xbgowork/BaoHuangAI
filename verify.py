# Copyright (c) 2027 xb (BaoHuangAI)
# SPDX-License-Identifier: LicenseRef-MITNC-1.0

"""Check the two weight files and compare all five positions to reference scores."""
from hashlib import sha256
import json
import math
from pathlib import Path

import torch

from baohuang_ai import rank_moves, role_of


HERE = Path(__file__).resolve().parent


def require(ok, message):
    if not ok:
        raise ValueError(message)


def main():
    torch.set_num_threads(1)
    hashes = (HERE / "weights" / "SHA256SUMS").read_text(encoding="ascii")
    expected = {name: digest for digest, name in (line.split() for line in hashes.splitlines())}
    require(set(expected) == {"v42.pt", "v72-series.pt"}, "缺少权重校验信息")
    for name, digest in expected.items():
        with (HERE / "weights" / name).open("rb") as stream:
            h = sha256()
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                h.update(chunk)
        require(h.hexdigest() == digest, f"{name} 与发行包中的校验值不符")
    examples = HERE / "examples"
    reference = json.loads((examples / "expected.json").read_text(encoding="utf-8"))
    require(set(reference) == {"opening", "follow", "tribute", "lead", "endgame"}, "示例不完整")
    roles = set()
    for name, results in reference.items():
        pos = json.loads((examples / f"{name}.json").read_text(encoding="utf-8"))
        roles.add(role_of(pos))
        for model in ("v42", "v72-series"):
            case = f"{name} / {model}"
            ref = results[model]
            rows = rank_moves(pos, model=model)
            require(len(rows) == len(pos["actions"]) == len(ref["probabilities"]), case)
            require(sorted(r["index"] for r in rows) == list(range(len(rows))), case)
            require(rows[0]["index"] == ref["top"], f"{case} 首选不同")
            probs = [r["probability"] for r in rows]
            require(math.isclose(sum(probs), 1, abs_tol=2e-6), case)
            require(probs == sorted(probs, reverse=True), case)
            for row in rows:
                i = row["index"]
                require(row["cards"] == pos["actions"][i], case)
                require(math.isclose(row["probability"], ref["probabilities"][i],
                                     abs_tol=5e-5, rel_tol=1e-4), f"{case} 候选 {i} 的概率不同")
        print(f"通过  {name}  ·  {len(pos['actions'])} 种候选")
    require(roles == set("EGR"), "缺少角色示例")
    print("两套权重校验通过，三个角色的示例首选与参考结果一致，全部候选概率在容差内。")


if __name__ == "__main__":
    main()
