# SDAE：大语言模型多智能体任务规划的阶段解耦归因式测评

**Stage-Decoupled Attribution Evaluation (SDAE) for LLM-based Multi-Agent Task Planning**

## 简介

本仓库验证SDAE方法——一种面向多阶段 LLM 多智能体规划框架的阶段解耦归因式测评方法。核心思想是把端到端成功率拆解到各阶段，量化每个阶段对整体失败的贡献：

- **L(-1) 预检闸门**：金标准与任务数据的可用性检查；
- **L0 端到端基线**：真实计划在仿真器中物理执行，得到端到端指标；
- **L1 隔离测评**：对单个阶段做契约检查与分配最优性对比；
- **L2 反事实归因**：枚举 8 种阶段替换组合，用 Shapley 值计算各阶段贡献分。

实验平台为 AI2-THOR（headless），LLM 后端为 DeepSeek（`deepseek-chat`）。报告指标：E2E（端到端得分）、GCR（金标准条件达成率）、RU（资源利用）、Exe（动作执行率）、SR（成功率）。

> **声明**：本项目的多智能体任务规划基础框架来自开源项目 [SMART-LLM](https://github.com/SMARTlab-IU/SMART-LLM)（Kannan et al., arXiv:2309.10062），在此基础之上进行 SDAE 测评方法的实现、验证与扩展。

## 环境要求

- Python 3.11+
- 使用windows需安装Linux 或 WSL

## 安装

```bash
pip install -r requirements.txt
```

## 配置

将 DeepSeek API Key 写入项目根目录的 `api_key.txt`：

```bash
echo "sk-你的密钥" > api_key.txt
```

LLM 接口地址默认为 `https://api.deepseek.com`，可通过环境变量 `LLM_BASE_URL` 覆盖。

## 复现实验

论文主实验为三轮独立采样：

```bash
# 1) 计划生成 + AI2-THOR 物理执行（每轮换 --seed 0/1/2）
python evaluation/run_thor_eval.py --subset all --seed 0

# 2) 反事实替换 + Shapley 归因（每轮对应种子）
python evaluation/run_shapley_thor.py --subset all --seed 0

# 3) 汇总论文数字（读取三轮结果，输出均值口径）
python evaluation/paper_numbers_mean.py
```

辅助分析脚本（均在 `evaluation/` 下）：`contract_three_rounds.py`（契约违规汇总）、`log_audit.py`（日志审计）、`stability_analysis.py`（轮间稳定性）、`meta_validation*.py`（可信度检验：指标权重敏感性、缺陷注入）。

评测任务集与金标准见 `evaluation/golden_labels*.json` 与 `data/final_test/`。

## 目录结构

```
├── api_key.txt            # LLM 密钥
├── data/                  # AI2-THOR 连接、任务定义、计划模板
│   ├── aithor_connect/    # 仿真器连接与线程控制
│   ├── final_test/        # 32 个任务的场景配置
│   └── pythonic_plans/    # 计划生成模板
├── scripts/               # 计划执行与 LLM 调用入口
├── resources/             # 动作原语与机器人定义
├── evaluation/            # SDAE 评测全流程
│   ├── run_thor_eval.py   # L0/L1：计划生成+物理执行
│   ├── run_shapley_thor.py# L2：反事实替换与 Shapley 归因
│   ├── sdae_core.py       # 评分核心（指标与意图结算）
│   └── results/           # 结果凭证（见下）
└── paper/                 # 论文图表及生成脚本
```

## 结果凭证（evaluation/results/）


| 文件 / 目录                                                        | 内容                                                                          |
| ------------------------------------------------------------------ | ----------------------------------------------------------------------------- |
| `thor_logs/`                                                       | 336 个 rollout 执行日志（real/cf/opt × 种子 0/1/2）                          |
| `thor_shapley/<task>/`                                             | 每任务的`code_plan.py`、`executable_plan.py`、`log.txt`（真实计划与执行记录） |
| `thor_meta_inj/<task>__inj_*`                                      | 缺陷注入实验的同名凭证                                                        |
| `golden_labels*.json`（`evaluation/` 下）                          | 金标准参照计划标注                                                            |
| `paper_numbers_mean.txt` / `physical_harmonised_{s1,s2,mean}.json` | 论文主表数字（三轮均值及分轮）                                                |
| `shapley_thor_all31{,_s1,_s2}.json`                                | 三轮 Shapley 贡献分明细                                                       |
| `contract_three_rounds.json`                                       | 契约违规（三轮并集）                                                          |
| `results.json` / `thor_validation*.json`                           | 全量评测与验证结果                                                            |
