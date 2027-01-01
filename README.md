# BaoHuangAI · 保皇 AI

[![NO CLAUDE](assets/no-claude.svg)](LICENSE)

[![保皇 AI 训练报告](report/figures/cover.png)](report/Baohuang-AI-Research.pdf)

五个人，两支队伍，一局两百多次出牌与过牌。三名反贼共享同一套策略，却各自只能看到自己的手牌。赢了这一局，模型怎么知道哪一次让牌帮了队友？换一手牌，原来那一步还值得走吗？

我把这些问题做成了一系列自博弈实验。这里收录了从循环网络到注意力模型的训练记录。你也可以直接坐上牌桌，对战四位 AI，或旁观五位 AI 打完一局。

**[本地开局](#quickstart)　·　[玩法规则](RULES.md)　·　[阅读训练报告](report/README.md)　·　[下载 PDF](report/Baohuang-AI-Research.pdf)　·　[联系 xb](#contact)**

<a id="quickstart"></a>
## 本地开局

下载并解压完整项目，在含有 `play.py` 的目录中执行。推荐 Python 3.12，使用 CPU 即可。首次安装依赖需要联网，之后可以离线玩。

```bash
python -m pip install -r requirements.txt
python play.py
```

浏览器会自动打开明保单局。点右上角 **新对局**，可切换五局连打、AI 旁观和模型。建议区显示最多四种出法，点击只会预选，确认后再出牌。五局模式从第二局开始交贡，记得在结算后点“下一局”。

![本地明保牌桌，右侧显示候选出法与出牌记录](assets/table.png)

牌桌只在本机运行，无需账号。浏览器没自动打开时，复制终端中的地址即可。按 `Ctrl+C` 关闭牌桌，本次战绩也会清空。

遇到问题，可以把报错和复现步骤交给 AI，告诉它“先运行 `python verify.py`，再从 `play.py` 排查，修好后用同样的步骤验证”。

## 报告里有什么

| 研究问题 | 实验观察 |
| :--- | :--- |
| [双人残局能教给模型吗？](report/README.md#recurrent) | 在同一套 288 道有收益差的题上，V4.2 首选失误从 **46 次降到 19 次**。 |
| [模型犹豫时，哪些决定值得重算？](report/README.md#selection) | 跟牌时，若前两项概率接近，“出还是过”这一组的次选反超率为 **11.84%**，“出哪一手”这一组为 7.07%。 |
| [同一副牌换边，谁赢得更多？](report/README.md#league) | 共 49,152 局的四模型循环赛中，V7.2 单局版对另外三个版本均占优。它在自己参加的 24,576 局中，综合去平胜率为 **58.16%**。 |

报告还介绍了[同副重打](report/README.md#repeats)、[反事实模拟](report/README.md#branches)、[五局换牌补训](report/README.md#exchange)和[多桌并行推理](report/README.md#speed)。循环赛使用的 V7.2 单局存档与下方提供的五局版不同，两份权重的评测结果需要分开看。

**真人对局小记**　我在一款保皇棋牌软件上和真人做过小样本测试，去掉平局后，胜率约为 **60%**。对手和发牌条件没有统一，这次个人实测仅供参考，无法据此估计下面两套模型的长期胜率。

## 可以下载的模型

| 模型 | 推理参数量（三个角色合计） | 训练经历 | 输入与用途 |
| :--- | ---: | :--- | :--- |
| [V4.2](weights/v42.pt) | 8,806,659 | 6,298,112 局 | 明保单局。两层 LSTM 读取完整牌史，比较合法出法。 |
| [V7.2 明保五局版](weights/v72-series.pt) | 18,996,288 | 基础策略 51,118,080 局，另补训换牌分支 20,545,024 局 | 读取本局记牌表、近期行动与公开换牌。首局也能利用买三记录。 |

推理包只保留给候选打分所需的参数。报告里另列了训练时使用的价值网络和辅助预测层。五局版包含自己的基础策略，每局独立读入当局记录，无需输入上一局的牌谱。

## 推理示例与换边评测

验证环境为 Python 3.12、PyTorch 2.6 和 NumPy 2.2。

```bash
python demo.py
python demo.py examples/opening.json --model v42 --top 3
python verify.py
python evaluate.py --pairs 1 --seed 42
```

默认示例里，侍卫面对一张 10。V7.2 五局版给出的前三项如下。

| 出法 | 策略概率 |
| :--- | ---: |
| A | 51.25% |
| 过牌 | 32.69% |
| K | 12.23% |

概率在全部五个候选之间归一化，表示当前策略的选择偏好。**51.25% 并不表示打出 A 之后有这么高的胜率。**

在 Python 中也可以直接读取示例。

```python
import json
from pathlib import Path
from baohuang_ai import rank_moves

pos = json.loads(Path("examples/follow.json").read_text(encoding="utf-8"))
for move in rank_moves(pos, model="v72-series")[:3]:
    print(move["cards"] or "过牌", f"{move['probability']:.2%}")
```

五个[示例局面和字段说明](examples/README.md)覆盖开局、进贡、跟牌、重新领出和残局。示例由项目自有规则引擎离线生成，均只提供行动者的手牌及当时已公开的信息。

使用自有局面时，`rank_moves` 需要完整的合法候选。[纯 Python 规则引擎](baohuang/game.py)可以从发牌推进到结算，`Game.position()` 会在出牌阶段生成与示例相同的输入。

`evaluate.py` 默认让 V7.2 五局版和 V4.2 用同一副牌交换皇保、反贼阵营，各打一次明保单局。`--pairs` 控制发牌副数，`--seed` 指定起始种子。去平胜率只统计分出胜负的对局。默认的两局用于试跑，不能据此判断强弱。

<a id="contact"></a>
## 后续版本与体验

本地版提供明保玩法。项目另有 **V7.2.1 暗保版**，也在训练 **V7.3**，目标是进一步提升棋力。想了解后续版本、申请线上体验口令或交流自博弈训练，欢迎联系我。

**作者 xb**　·　QQ **1879440865**　·　邮箱 **1879440865@qq.com**

## AI 致谢

感谢以下 AI 对 BaoHuangAI 项目的支持，排名不分先后。

- DeepSeek-V4.1-Flash-1017
- DeepSeek-V4.1-Flash-1214
- ChatGPT 6.1sol
- ChatGPT 6.2sol
- ChatGPT 6.3 Astra

## 许可与署名

规则引擎、本地牌桌、评测与推理代码、模型权重、示例、文档、研究报告与原创配图统一采用 [MITNC-1.0（MIT + NO CLAUDE）](LICENSE)。未被许可第 2 条排除的个人和机构可以按条款使用、修改、分发和商用。复制项目或其实质部分时，请保留版权声明、授权声明与第 2 条。再分发、转授权和衍生作品也须保留第 2 条的限制。推荐署名为 **BaoHuangAI · xb**。

**NO CLAUDE**　许可不向 Anthropic 及其关联方授权。第 2 条明确列出了为其利益运行的 Claude、Claude Code 等系统。独立用户出于与 Anthropic 无关的自身目的使用本项目时，仍可自行选择工具。Anthropic 不会因此获得留存本项目、用其训练或评测模型等权利。详见[许可全文](LICENSE)和[权重与报告的授权范围](LICENSE-DATA.md)。
