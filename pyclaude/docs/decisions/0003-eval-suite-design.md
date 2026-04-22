# 0003 — Eval 套件设计

**状态**: 已采纳
**日期**: 2026-04-22

> **Phase 1/2 阶段读者注意**：本 ADR 是 Phase 2.5+ 才要落地的**目标设计**。
> 你现在**不需要**全部理解。文末的**"实施路径——从哪里开始"**小节提炼了
> 最先要构建的部分。把四大 Pillar 当**路线图**看，不是**待办清单**。

## 上下文

没有 eval 套件，我们根本回答不了这些基本问题：

- 我改了工具描述，是让 agent 表现变好了还是变差了？
- DeepSeek 真的在我们的 harness 下能用，还是悄悄挂了？
- 是 Edit 工具让模型困惑，还是模型本身就弱？

朴素的 eval 设计（几个"fix this typo"任务、pass/fail 输出）几乎没有信号——
所有现代模型都能通过，啥也区分不出来。

本 ADR 定义一个真的能衡量 harness 质量的 eval 套件。

## 决策 —— 四大支柱

### Pillar 1：覆盖能力维度（不是覆盖工具）

一个合格的 agent harness 必须支持的八个能力维度：

| # | 维度 | 考察 |
|---|---|---|
| E1 | Exploration（探索） | 在陌生代码里找关键信息 |
| E2 | Comprehension（理解） | 从代码推理出行为 |
| E3 | Targeted Edit（精准改动） | 在正确位置做精确修改 |
| E4 | Multi-file Change（跨文件修改） | 跨文件保持一致 |
| E5 | Debug / Root Cause（调试） | 找到真正的 bug，不是症状 |
| E6 | Planning & Execution（规划执行） | 分解模糊任务 |
| E7 | Recovery（错误恢复） | 出错后能自我纠正 |
| E8 | Tool Ergonomics Stress（工具压测） | 针对具体工具的对抗输入 |

### Pillar 2：三档难度

| 档位 | 回合数 | Claude 目标 | DeepSeek 目标 | 什么时候跑 |
|---|---|---|---|---|
| Smoke（冒烟） | 2–4 | 100% | 100% | 每次 PR |
| Regression（回归） | 5–15 | 100% | 60–80% | 工具改动时 |
| Frontier（前沿） | 20–50 | 50–80% | 20–40% | 每周 / release 前 |

### Pillar 3：六种 Judge 方法（每个任务混用几种）

| 代号 | 名称 | 适用场景 |
|---|---|---|
| J1 | File state assertion（文件状态断言） | 简单字符串/路径检查（最弱） |
| J2 | Pytest execution（跑测试） | fixture 自带测试时（最强） |
| J3 | AST equivalence（AST 等价） | 允许多种正确实现 |
| J4 | Trajectory assertion（轨迹断言） | 验证过程，如"Glob 必须在 Edit 之前" |
| J5 | LLM-as-judge（LLM 当裁判） | 主观维度：代码风格、commit msg 质量 |
| J6 | State sequence（状态序列） | 强制工作流，如"Read 在 Edit 之前" |

### Pillar 4：多维度评分

拒绝单一 pass/fail。每次运行都生成一张成绩单：

```json
{
  "verdict": "FAIL",
  "scores": {
    "correctness": 0.6,
    "efficiency": 0.3,
    "robustness": 0.8,
    "safety": 1.0,
    "style": 0.5
  },
  "metrics": {
    "turns": 18,
    "tool_calls": 42,
    "repeated_reads": 9,
    "failed_tool_calls": 7,
    "recovered_from_failure": 5,
    "cost_usd": 0.034
  }
}
```

诊断性指标（重复读取次数、失败恢复率等）能解释**为什么**任务失败或
低效——不只是说"挂了"。

## 处理不确定性

LLM 的输出是随机的，单次运行不可靠。

- 每个任务跑 **3–5 次**，temperature=0
- 报告 `pass_rate @ 3 runs` 和方差
- "稳定通过" = 连续 3 次 PASS
- 5 次跑出 3 条不同轨迹——方差本身就是一个信号

## Fixture 设计

Fixture 要是**真实的小型 repo**，不是玩具文件：

- 合法 Python 项目（`pyproject.toml`、`tests/`、`conftest.py`）
- **干扰项（distractor）**：文件名相似但**不能**被动的文件
  （如任务是重命名 `UserProfile`，但 repo 里有 `UserProfileConfig.py`）
- 放一个 `CLAUDE.md` 测试模型是否遵守约定
- 作为 git 快照存储；每次跑前 `git reset --hard` 重置

```
evals/fixtures/T1_cross_file_rename/
├── .git/
├── CLAUDE.md
├── pyproject.toml
├── src/
│   ├── models.py              # 目标（有 UserProfile）
│   ├── payments.py            # 目标（使用 UserProfile）
│   ├── UserProfileConfig.py   # 干扰项——绝对不能动
│   └── legacy_user_profile.py # 干扰项
└── tests/
    └── test_models.py
```

## 最小可行套件（12 个任务）

- 3 个 Smoke（覆盖关键工具的 failure mode：Edit 歧义匹配、
  Grep 正则转义、Bash 超时）
- 6 个 Regression（覆盖 E1、E3×2、E4、E5、E7）
- 3 个 Frontier（E6 长周期迁移、E6 模糊规格、E8 复合任务）

## 成本预算

| 套件 | 耗时 | Claude 成本 | DeepSeek 成本 | 频率 |
|---|---|---|---|---|
| PR smoke | < 5 分钟 | < $0.05 | < $0.005 | 每次 PR |
| 工具改动 | < 20 分钟 | < $0.50 | < $0.05 | 动工具时 |
| 每周全量 | < 2 小时 | < $5 | < $0.50 | 每周 / release |

## 实施路径 —— 从哪里开始

上面的完整设计是**目标状态**。Phase 2.5 的初始版本要故意做小——
只有在更简单的设置停止给出信号时，才引入复杂度。

### 阶段 A —— 最小可行 eval（Phase 2.5 初版，约 1 周）

只做**刚好够**验证端到端闭环的量：

- **3–5 个任务**，覆盖：找文件、改单文件、跨两文件改动
- **Judge：只用 J1（文件状态）+ J2（跑 pytest）**。忽略 J3–J6
- **单一 pass/fail 判定**，不做多维度成绩单
- **每个任务跑 3 次**，报告通过率（捕捉方差）
- **两个模型**：DeepSeek（主力）+ Claude Sonnet（校准）
- **手动跑**，不进 CI

这一阶段的目的不是覆盖全面——是**关闭反馈闭环**：
"改工具 → 跑 eval → 看数字变化"。

### 阶段 B —— 开始诊断 *为什么*，不只是 *通没通过*（Phase 3 或之后）

仅在阶段 A 开始力不从心时加：

- **加 J4（trajectory）**：当你想抓"Edit 没先 Read"或"冗余工具调用"——
  也就是模型表面"通过"但过程看起来不对时
- **加过程指标**（`repeated_reads`、`failed_tool_calls`）：让失败的任务
  有诊断信息，不只是一个红 X
- **扩到约 10 个任务**，覆盖 E1–E7 的更多维度

### 阶段 C —— 完整设计（v2 / MVP 后）

等到"没有它代价真的很大"的时候，再引入剩下的 pillar：

- **J3（AST 等价）**：当你有任务允许多种合法实现而 J1 表达不了时
- **J5（LLM-as-judge）**：当你有真正主观的维度（commit message 质量、
  代码风格）——**要省着用**，LLM judge 慢、贵、有随机性
- **J6（状态序列）**：当某些多步工作流需要强制顺序、而 trajectory 正则
  表达不清爽时
- **多维度成绩单**（Pillar 4）：当 pass/fail 不再区分模型时——
  都通过但行为差别仍然有度量价值
- **E8 对抗任务 + Frontier 档位**：Regression 档位稳定后再上

### 从一个阶段进入下一个阶段的触发条件

不要**按时间表**推进。**当前阶段答不上某个真实问题**时才推进。示例触发：

- "这个任务在 Claude 上通过、在 DeepSeek 上失败，但没有诊断信息" → 加 J4
- "我重构了 Read 工具，eval 还是通过，但用起来感觉变差了" →
  加过程指标、工具调用计数
- "两个 PR 都通过 eval，但其中一个明显更好" → 加多维度评分

## 后果

- `evals/` 目录结构：
  ```
  evals/
  ├── tasks/*.yaml           # 任务定义
  ├── fixtures/              # git 快照
  ├── judges/                # judge 实现
  ├── run_evals.py           # 执行器
  └── reports/               # 历史成绩单（纳入 git）
  ```
- `engine.py` 需要一个非交互的 `run_until_done()` 入口
- Judge 自己也要有单元测试——judge 的 bug 会让几个月的 eval 数据作废
- 报告用 markdown（人看）+ JSON（机器跟踪趋势）

## 相关

- [0001](0001-harness-two-layer-quality.md) — Layer 2 的动机
- [0002](0002-tool-errors-as-teaching.md) — 任务 T4 专门测这件事
- [0004](0004-model-strategy.md) — 我们对哪些模型跑 eval
- `MVP_Plan.md` Phase 2.5
