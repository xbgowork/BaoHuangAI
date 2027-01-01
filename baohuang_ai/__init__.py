# Copyright (c) 2027 xb (BaoHuangAI)
# SPDX-License-Identifier: LicenseRef-MITNC-1.0

"""BaoHuangAI · xb. Rank supplied legal moves for a declared-guard position."""
from functools import lru_cache
from pathlib import Path

import torch

from .features import encode, role_of
from .models import V42, V72Series

__all__ = ["rank_moves", "role_of"]
_MODELS = {"v42": V42, "v72-series": V72Series}
_WEIGHTS = Path(__file__).resolve().parent.parent / "weights"


@lru_cache(maxsize=2)
def _actors(model):
    weights = torch.load(_WEIGHTS / f"{model}.pt", map_location="cpu", weights_only=True)
    actors = torch.nn.ModuleDict({r: _MODELS[model]() for r in "EGR"})
    actors.load_state_dict(weights, strict=True)
    return actors.eval().requires_grad_(False)


@torch.inference_mode()
def rank_moves(position, model="v72-series"):
    """Return every candidate sorted by policy probability, preserving ties by index."""
    if model not in _MODELS:
        raise ValueError("可选模型为 v42 和 v72-series")
    role = role_of(position)
    arrays = encode(position, series=model == "v72-series")
    logits = _actors(model)[role](*(torch.from_numpy(x) for x in arrays))
    if not torch.isfinite(logits).all():
        raise ValueError("模型分数异常，请核对输入和权重")
    probs = logits.softmax(0).tolist()
    return [
        {"index": i, "cards": list(position["actions"][i]), "probability": probs[i]}
        for i in logits.argsort(descending=True, stable=True).tolist()
    ]
