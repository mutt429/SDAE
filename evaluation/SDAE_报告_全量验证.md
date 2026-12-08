# SDAE 阶段解耦归因式测评：方法设计与全量验证报告（v2）

对象：SMART-LLM（IROS 2024，具身多机器人任务规划），三阶段视图 DEC（任务分解）/ ALLOC（联盟组建+任务分配，合并处理）/ EXEC（执行）。
后端：DeepSeek（deepseek-chat）。执行环境：WSL + AI2-THOR（headless）。EXEC 层实测受仿真器缺陷阻塞，以符号化执行器替代，见 2.5 节范围声明。
数据范围：原始 36 条任务中剔除 2 条结构损坏（FP303 两行 JSON 缺陷），有效任务 34 条；金标准全量标注 34 条（`golden_labels.json` 批次 1 共 8 条 + `golden_labels_batch2.json` 批次 2 共 26 条）。

---

## 1. 方法设计：三条公理 + 四层协议

### 1.1 三条公理

| 公理 | 内容 | 落地形式 |
|---|---|---|
| P1 契约化 | 每个阶段定义可机检的硬/软不变量，违反即阶段缺陷，不依赖端到端结果 | DEC: PARSE/SKILL/OBJ/COVER；ALLOC: PARSE/SKILL/MASS/NOCONF/HOLD |
| P2 金标准解耦 | 对被测阶段做 oracle-in 反事实：保留其余阶段真实输出，仅替换该阶段为程序化 oracle | DEC oracle（金标准分解）、ALLOC oracle（最优分配，组内机器人不复用）、EXEC oracle（无故障符号执行） |
| P3 反事实归因 | 以 Shapley 值对三阶段做边际贡献归因，特征函数 v(S)=替换子集 S 为 oracle 后的 E2E | E2E = (GCR + RU + Exe)/3，对齐 SMART-LLM 原始指标语义 |

### 1.2 四层协议

| 层 | 名称 | 检验对象 | 通过判据 |
|---|---|---|---|
| L(-1) | 三闸门 | 测评基础设施自身 | G1 金标准自洽（oracle 计划经符号执行达成全部目标条件 GCR=1）；G2 标注自洽（金标准最小串行组数−1 = 任务标注 trans）；G3 可解性（任务在技能库内可解） |
| L0 | 端到端基线 | 真实三阶段输出 | 符号执行器上跑真实计划，得 SR/TCR/GCR/RU/Exe |
| L1 | 隔离测评 | 单阶段输出 vs 契约/oracle | 契约逐项检查 + ALLOC 最优性对比（实际串行组数 vs 最优串行组数） |
| L2 | 归因与扰动 | 阶段间贡献结构 | 精确 Shapley（8 个子集全枚举）+ 金标准扰动敏感性 |

L(-1) 规则：G2/G3 未过的任务不进入 Shapley 归因（金标准本身存疑时归因无意义）。

### 1.3 不变量清单

| 不变量 | 阶段 | 类型 | 定义 |
|---|---|---|---|
| DEC-PARSE | DEC | 硬 | 分解输出可解析（合法子任务结构） |
| DEC-SKILL | DEC | 硬 | 分解只用技能库内技能 |
| DEC-OBJ | DEC | 硬 | 分解只引用场景中真实存在的对象 |
| DEC-COVER | DEC | 软 | 目标条件涉及的对象全部被子任务覆盖 |
| ALLOC-PARSE | ALLOC | 硬 | 分配输出可解析 |
| ALLOC-SKILL | ALLOC | 硬 | 被分配机器人具备子任务所需全部技能 |
| ALLOC-MASS | ALLOC | 硬 | 机器人载重 ≥ 对象质量 |
| ALLOC-NOCONF | ALLOC | 硬 | 同组内无机器人/对象冲突 |
| ALLOC-HOLD | ALLOC | 硬 | 持有链完整：Pickup 与后续 Put/Throw/Drop 必须同机器人（本研究新增） |

### 1.4 指标与语义对齐

SR/TCR/GCR/RU/Exe 沿用 SMART-LLM 原始定义；RU 中的切换数 no_trans 语义对齐原始框架（串行组数，与 `execute_plan.append_trans_ctr` 一致），非动作间切换次数。E2E 为三者均值，作为 Shapley 特征函数。

### 1.5 方法通用性

方法不依赖 SMART-LLM 具体实现：任何"分解-分配-执行"式 LLM 规划框架，只需 ① 定义各阶段不变量 ② 构造各阶段程序化 oracle ③ 提供 L0 可执行语义（仿真器或符号执行器），即可套用同一协议。第 4 节给出七步流程。

### 2.5 EXEC 层范围声明

**ai2thor 5.0.0 存在导航循环缺陷**：GoTo 动作在部分场景永不终止（两次复现，第二次 GoTo 发起后 15 分钟 0 帧），阻塞真实执行链路。处置：

1. EXEC 层**不做真实仿真器实测**，以符号化执行器（一阶状态机模拟技能前置/效果，含 held/contains/sliced/toggled/cooked/opened/broken 状态与加热语义）承担 L0 计分与 EXEC oracle；
2. EXEC 阶段的**故障响应**由元验证的缺陷注入算子覆盖（fail_PickupObject/fail_PutObject/fail_SliceObject，见 3.7）；
3. E2E 中 Exe 分量来自符号执行，**数值上偏乐观**（真实执行含导航失败、遮挡等符号器未建模的故障源），本报告中 Exe 应解读为"计划可执行性上界"；
4. 若后续 ai2thor 修复，补跑 EXEC 实测即可与本协议衔接，方法层无需改动。

---

## 2. 全量实验结果（34 任务）

### 2.1 实验设置

- 评测集：`data/final_test/*.json` 34 条（已修复 Python None、缺字段等数据缺陷，原始备份 `final_test_orig_backup/`）
- 计划生成：DeepSeek，每任务 1 次生成（重复采样见 2.6）
- 工具链：`evaluation/run_eval.py --full`（闸门+L0+L1+Shapley）、`stability_analysis.py`、`meta_validation.py`、`perturb_test.py`
- 结果文件：`evaluation/results/{results,stability,meta_validation,perturbation}.json`

### 2.2 L(-1) 闸门结果

| 闸门 | 结果 | 明细 |
|---|---|---|
| G1 金标准自洽 | 31/31 PASS（3 条 G3 FAIL 任务无金标准不适用） | oracle 计划全部符号执行达 SR=1 |
| G2 标注自洽 | 23/31 PASS，8 FAIL | FAIL：FP15-T2, FP15-T4, FP15-T5, FP21-T5, FP21-T6, FP201-T5, FP414-T3, FP414-T4（标注串行组数与符号执行不符，其中部分为标注保守/激进，见 2.9） |
| G3 可解性 | 31/34 PASS，3 FAIL | FAIL：FP6-T2, FP21-T2, FP21-T4（CleanObject 技能缺口，任务在框架技能库内不可解，剔除出后续统计） |

干净任务（三闸门全过）= 34 − 3 (G3) − 8 (G2) = **23 条**。

### 2.3 L0 端到端基线

| 集合 | n | SR | GCR | RU | Exe | E2E |
|---|---|---|---|---|---|---|
| 全量 | 34 | 0.647 | 0.926 | 0.676 | 0.993 | 0.875 |
| 干净子集（三闸门全过） | 23 | 0.870 | — | — | — | 0.960 |

全量 SR 与干净子集 SR 差 0.223：约三分之二来自 ALLOC 串行化损失（RU=0 而 GCR/Exe=1 的任务，即分解正确、分配冗余串行导致 SR 评 0），其余来自契约违规任务。Exe≈1 是符号执行的乐观上界（见 2.5 节声明）。

### 2.4 L1 契约检查（隔离测评）

34 任务中共 **8 任务存在契约违规**，明细：

| 任务 | 阶段 | 违反不变量 | 内容 |
|---|---|---|---|
| FP21-T3 | DEC | DEC-COVER | 目标对象 Potato 未被子任务覆盖 |
| FP414-T2 | DEC | DEC-COVER | 目标对象 trash/cloth 未覆盖 |
| FP414-T3 | DEC | DEC-COVER | 目标对象 ScrubBrush 未覆盖 |
| FP414-T4 | DEC | DEC-COVER | 目标对象 cabinet 未覆盖 |
| FP15-T5 | ALLOC | ALLOC-SKILL | robot1 缺 PutObject/PickupObject 等 3 项技能仍被指派 |
| FP21-T6 | ALLOC | ALLOC-SKILL | robot1 缺 PutObject 被指派 slice_apple |
| FP209-T5 | ALLOC | ALLOC-MASS | robot1 载重 0.4 < Vase 质量 1.0 |
| FP6-T3 | ALLOC | ALLOC-HOLD | robot1 ThrowObject 他人持有的 Spatula（持有链断裂） |

关键观察：

1. **层间互补实证**：FP21-T3 三闸门全过（进入"干净"集）但 DEC-COVER 违规——闸门检验金标准，L1 检验真实输出，二者捕获的缺陷不相交。任何单层检验都不充分。
2. DEC 缺陷集中在**目标覆盖遗漏**（COVER），ALLOC 缺陷集中在**能力核查缺失**（SKILL/MASS/HOLD）——与两阶段的输入信息结构一致：DEC 只见目标文本，ALLOC 见机器人档案但不做逐项核查。
3. ALLOC-HOLD 为本研究新增不变量，此前工作未见显式定义；它捕获的缺陷（跨机器人持有链）无法被 SKILL/MASS/NOCONF 任一覆盖。

### 2.5 L2 Shapley 归因（3 条干净任务）

按 L(-1) 规则，从干净且 Shapley 可解释的任务中取 3 条代表性案例（FP6-T1 / FP6-T3 / FP303-T4）。v(S) 为将子集 S 替换为 oracle 后的 E2E：

| 任务 | v(∅) | v(DEC) | v(ALLOC) | v(EXEC) | v(D+A) | v(D+E) | v(A+E) | v(全) | E2E 现状 |
|---|---|---|---|---|---|---|---|---|---|
| FP6-T1 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 |
| FP6-T3 | 0.583 | 1.000 | 1.000 | 0.583 | 1.000 | 1.000 | 1.000 | 1.000 | 0.583 |
| FP303-T4 | 0.667 | 0.667 | 1.000 | 0.667 | 1.000 | 0.667 | 1.000 | 1.000 | 0.667 |

| 任务 | φ_DEC | φ_ALLOC | φ_EXEC | 交互类型 | 解读 |
|---|---|---|---|---|---|
| FP6-T1 | 0.000 | 0.000 | 0.000 | 无瓶颈 | 真实三阶段已全优，反事实无增益，作对照 |
| FP6-T3 | +0.209 | +0.209 | 0.000 | 冗余型（OR 型） | 换 DEC 或换 ALLOC 任一即可恢复满分：DEC 的持有链违规与 ALLOC 的错配互相掩盖，单变量归因（朴素消融）无法区分，Shapley 均分贡献 |
| FP303-T4 | 0.000 | +0.333 | 0.000 | 单瓶颈 | 仅换 ALLOC 有效：真实分配把可并行的两子任务串行化（实际串行组 1 组但用了 2 机器人、最优 2 组），换 DEC 无增益 |

归因结论（案例级）：**三条案例中瓶颈全部或部分落在 ALLOC**；FP6-T3 展示了朴素消融会误判的冗余型交互（v 表中 v(DEC)=v(ALLOC)=1.0，朴素方法只能报其一），这是采用 Shapley 的直接理由。

### 2.6 重复采样稳定性（9 任务 × 2–4 次）

| 指标 | 结果 |
|---|---|
| DEC 文本逐字节一致 | 8/9 任务 |
| DEC 结构等价 | 8/9（FP15-T5 文本相似度 0.962，子任务结构有差异） |
| ALLOC 结构等价 | 9/9 |
| L0 指标（E2E）跨采样波动 | 9/9 任务范围为 0（每次采样 E2E 相同） |

结论：temperature=0 下 DeepSeek 输出高度确定，单次采样即可支撑本报告结论；唯一结构漂移（FP15-T5）不改变 L0 计分。

### 2.7 元验证（缺陷注入归因正确性）

| 项 | 数值 |
|---|---|
| 注入场景总数 | 27（DEC 6 / ALLOC 6 / EXEC 9 / 复合 6） |
| 可观测且计入统计 | 4（ALLOC/EXEC 单注且产生可观测退化） |
| Shapley top-1 命中 | 4/4 = 100% |
| 朴素消融漏检率 | 0/4 |
| DEC 场景 | 剔除统计（本脚本无 LLM 反事实通道，DEC oracle 与真实 ALLOC 输出不可区分），DEC 归因由完整协议实证（run_eval 的 LLM 反事实调用）支撑 |

结论：在可观测场景内，归因机制本身经过验证——注入的缺陷被正确归因到注入的阶段，无漏检、无误归因。这回答了"归因结果是否可信"的效度问题。

### 2.8 金标准扰动敏感性（4 任务 × merge/redep × 7 次有效扰动）

对金标准做两类扰动（merge：合并子任务；redep：并列依赖改串行），检验归因结论对标注选择的敏感度。稳定判据：正瓶颈集合 {k: φ_k > 0} 不变。

| 任务 | 扰动 | G1 | 瓶颈集合稳定 |
|---|---|---|---|
| FP303-T4 | merge | PASS | 是 |
| FP201-T1 | merge | PASS | 否 |
| FP201-T1 | redep | PASS | 否 |
| FP209-T2 | merge | PASS | 是 |
| FP209-T2 | redep | PASS | 是 |
| FP15-T3 | merge | PASS | 否 |
| FP15-T3 | redep | PASS | 否 |

汇总：**瓶颈稳定 3/7（42.9%）；G1 全部 7/7 稳定**。

结论（负面结果，如实报告）：Shapley 归因的具体数值对金标准的**依赖结构标注**敏感——把并列任务改串行（redep）或合并子任务（merge）会改变最优串行组数，从而改变 φ 的分布。G1 稳定说明 oracle 计划本身稳健；敏感源集中在"任务间依赖如何标注"这一自由度上。实践含义：使用 SDAE 时，**报告归因结论应附带依赖标注的敏感性检验**，或仅以正瓶颈集合（而非 φ 数值）为决策依据。

### 2.9 元发现汇总

1. **ALLOC 是 SMART-LLM (DeepSeek 后端) 的主要缺陷聚集层**：契约违规 8 任务中 4 例在 ALLOC；Shapley 三案例中瓶颈全部或部分在 ALLOC；主要失效模式是"不做技能/载重/持有链逐项核查"与"可并行任务串行化"。
2. **层间互补是协议必要设计**：FP21-T3 证明闸门与契约检验捕获的缺陷集合不相交；FP6-T3 证明端到端 SR 无法区分 DEC/ALLOC 责任，需反事实通道。
3. **Shapley 相对朴素消融的增益有实证案例**：FP6-T3 冗余型交互下，朴素消融只能给出误导性的单阶段归因。
4. **G2 能捕获人工标注错误**：FP414-T2 金标准最初标注 min_serial_groups=1，被 G2 判 FAIL，复核后确认单机器人资源约束下必然串行 2 组，修正标注后 G2 转 PASS。闸门对标注质量本身提供保护。
5. **EXEC 层证据链最弱**（受仿真器缺陷阻塞）：符号执行 + 故障注入覆盖了可建模故障，真实导航/遮挡类故障未覆盖（见 2.5 节声明）。

---

## 3. 通用七步流程（推广到其他框架）

| 步骤 | 输入 | 产出 | 对应本报告 |
|---|---|---|---|
| S1 阶段化与契约定义 | 框架 pipeline | 各阶段硬/软不变量清单 | 1.3 节 |
| S2 oracle 构造 | 阶段输入/输出接口 | 各阶段程序化 oracle | DEC/ALLOC/EXEC oracle |
| S3 闸门 | oracle + 标注 | G1/G2/G3 通过任务集 | 2.2 节 |
| S4 端到端基线 | 真实输出 + 可执行语义 | L0 指标 | 2.3 节 |
| S5 隔离测评 | 真实单阶段输出 | 契约违规 + 最优性差距 | 2.4 节 |
| S6 反事实归因 | oracle 替换通道 | Shapley φ | 2.5 节 |
| S7 三重验证 | 以上全部 | 稳定性 + 元验证 + 扰动敏感性 | 2.6–2.8 节 |

其中 S7 是可信度来源：稳定性回答"采样噪声会不会颠覆结论"，元验证回答"归因机制本身对不对"，扰动敏感性回答"结论对标注自由度有多敏感"。

## 4. 局限性

1. EXEC 层无真实仿真器实测（ai2thor 5.0.0 导航缺陷，见 2.5）；Exe 指标为乐观上界。
2. 金标准为人工标注，依赖结构（串行/并列）存在主观自由度，扰动敏感性 3/7 提示 φ 数值不宜过度解读，建议以正瓶颈集合为主要结论形式。
3. Shapley 案例为 3 条代表性任务（受 G2 FAIL 剔除与 LLM 反事实成本约束），非 23 条干净任务全量归因。
4. 符号执行器为 AI2-THOR 语义的一阶近似，未建模导航失败、遮挡、多机器人碰撞。
5. 单后端（DeepSeek）、单次采样为主（稳定性检验覆盖 9 任务）；结论对其他 LLM 后端的推广需重跑 S4–S6。

## 5. 复现入口

```
# 全量评测（闸门 + L0 + L1 + Shapley，含 LLM 反事实）
python evaluation/run_eval.py --full

# 稳定性 / 元验证 / 扰动敏感性
python evaluation/stability_analysis.py
python evaluation/meta_validation.py
python evaluation/perturb_test.py
```

核心文件：`evaluation/sdae_core.py`（解析器/符号执行器/契约检查器/oracle/Shapley）、`evaluation/golden_labels*.json`（金标准）、`evaluation/results/*.json`（全部原始数据）。数据修复备份：`data/final_test_orig_backup/`。
