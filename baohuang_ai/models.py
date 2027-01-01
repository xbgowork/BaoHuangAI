# Copyright (c) 2027 xb (BaoHuangAI)
# SPDX-License-Identifier: LicenseRef-MITNC-1.0

"""BaoHuangAI · xb. CPU inference for one public position at a time."""
from __future__ import annotations

import torch
from torch import nn
from torch.nn import functional as F


def mlp(widths):
    layers = []
    for a, b in zip(widths, widths[1:]):
        layers.extend([nn.Linear(a, b), nn.ReLU()])
    return nn.Sequential(*layers)


class V42(nn.Module):
    """Two-layer recurrent memory and direct state/action interaction."""

    def __init__(self):
        super().__init__()
        self.event_encoder = nn.LSTM(150, 320, 2, batch_first=True)
        self.context = mlp([587, 512, 512, 512, 512])
        self.action_encoder = mlp([76, 128, 128])
        self.scorer = nn.Sequential(mlp([640, 512]), nn.Linear(512, 1))
        self.interaction_projection = nn.Linear(512, 128, bias=False)

    def forward(self, state, actions, events):
        history, _ = self.event_encoder(events[None])
        context = self.context(torch.cat([state, history[:, -1]], dim=1))
        move = self.action_encoder(actions)
        layer = self.scorer[0][0]
        fixed = F.linear(context, layer.weight[:, :512], layer.bias)
        varying = F.linear(move, layer.weight[:, 512:])
        logits = self.scorer[1](F.relu(fixed + varying)).flatten()
        return logits + (self.interaction_projection(context) * move).sum(1) / 128**0.5


class Residual(nn.Module):
    def __init__(self):
        super().__init__()
        self.block = nn.Sequential(nn.LayerNorm(768), nn.Linear(768, 1024),
                                   nn.SiLU(), nn.Linear(1024, 768))

    def forward(self, x):
        return x + 0.5 * self.block(x)


class PublicAttention(nn.Module):
    """Four queries read five seat summaries and the last seven moves."""

    def __init__(self):
        super().__init__()
        self.seats = nn.Linear(68, 256)
        self.moves = nn.Linear(22, 256)
        self.position = nn.Parameter(torch.zeros(1, 12, 256))
        self.query = nn.Linear(768, 128)
        self.project = nn.Linear(128, 768, bias=False)

    def forward(self, x, context):
        records = x[:, 267:607].reshape(1, 5, 68)
        recent = x[:, 614:768].reshape(1, 7, 22)
        tokens = torch.cat([self.seats(records), self.moves(recent)], dim=1)
        keys, values = F.silu(tokens + self.position).reshape(1, 12, 2, 4, 32).unbind(2)
        q = self.query(context).reshape(1, 1, 4, 32)
        dot = (q * keys).sum(-1) * (32 ** -0.5)
        mask = F.pad(recent[:, :, :5].abs().sum(-1) > 0, (5, 0), value=True)
        weights = dot.masked_fill(~mask[:, :, None], -torch.inf).softmax(1)
        return self.project((values * weights[..., None]).sum(1).flatten(1))


class Exchange(nn.Module):
    """A bounded, per-candidate correction from the current deal's transfers."""

    def __init__(self):
        super().__init__()
        self.ledger = nn.Linear(480, 96, bias=False)
        self.facts = nn.Linear(32, 96, bias=False)
        self.position = nn.Linear(779, 96)
        self.read = nn.Linear(96, 96, bias=False)
        self.query = nn.Linear(96, 64, bias=False)
        self.action = nn.Linear(80, 64, bias=False)

    def forward(self, x, context, moves):
        info = self.facts(x[:, 768:800]) + self.ledger(x[:, 800:])
        pos = self.position(torch.cat([F.layer_norm(context, (512,)), x[:, :267]], 1))
        h = F.silu(info) * (1 + pos.tanh())
        h = h + F.silu(self.read(h))
        offset = (self.query(h) * self.action(moves).tanh()).sum(1)
        return 2 * (offset * 0.5).tanh()


class V72Series(nn.Module):
    def __init__(self):
        super().__init__()
        self.input = nn.Sequential(nn.Linear(768, 768), nn.SiLU())
        self.attention = PublicAttention()
        self.trunk = nn.Sequential(Residual(), Residual(), Residual(),
                                   nn.LayerNorm(768), nn.Linear(768, 512), nn.SiLU())
        self.query = nn.Linear(512, 384)
        self.action = nn.Sequential(nn.Linear(80, 192), nn.SiLU(), nn.Linear(192, 192))
        self.score = nn.Linear(192, 1, bias=False)
        self.exchange = Exchange()

    def forward(self, state, actions, events):
        # Recent actions and the public hand ledger are already in state.
        base = self.input(state[:, :768])
        context = self.trunk(base + self.attention(state, base))
        shift, gate = self.query(context).chunk(2, dim=1)
        move = self.action(actions)
        logits = self.score(F.silu(move + shift) + move * gate.tanh()).flatten()
        return logits + self.exchange(state, context, actions)
