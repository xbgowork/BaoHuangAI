# Copyright (c) 2027 xb (BaoHuangAI)
# SPDX-License-Identifier: LicenseRef-MITNC-1.0

"""Declared-guard Bao Huang. The rules have no third-party dependencies."""
from .game import Game, tribute_plan
from .cards import FACES, RANKS, label, legal_moves

__all__ = ["Game", "tribute_plan", "FACES", "RANKS", "label", "legal_moves"]
