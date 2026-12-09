---
name: ai-eval-designer
description: >-
  AI 产品三层评测闭环与 Golden Dataset（黄金评测集）设计 Skill。基于 MIT 开源项目 phuryn/pm-skills
  (intended-vs-implemented / metrics-dashboard) 深度二创改造：帮你从 0 产出 L1–L3 分层评测集 JSON 模板、
  一票否决合规红线、LLM-as-a-Judge 评分 Rubric 与四层 BadCase 归因表。
metadata:
  author: yingyu
  adapted_from: phuryn/pm-skills (pm-ai-shipping/skills/intended-vs-implemented)
  upstream_license: MIT
  version: "1.0.0"
---

# AI 评测体系与 Golden Dataset 设计器 (`ai-eval-designer`)

> **开源二创说明**：本 Skill 基于 Pawel Huryn 开源的 `phuryn/pm-skills`（`intended-vs-implemented`，MIT 协议）深度改造，结合中文企业级与金融 AI 落地实践沉淀为可执行的评测设计工具，保留上游 MIT 许可与署名。

## 适用场景

- 准备上线一个新的 Agent / RAG / 对话应用，拒绝“自己测了 10 条感觉不错就发版”；
- 需要从 0 构建 50–100 条高信噪比黄金评测集（Golden Dataset）；
- 线上出现频繁 BadCase，需要系统做四层归因并防止改 Prompt 引发回归退化；
- 准备替换基座模型或调整检索策略，需要跑可量化的 Regression Diff 对比。

## 两条硬纪律

1. **禁止“闭门造车灌水题”**：设计评测样例必须包含真实口语噪音、多轮改口和越界红线陷阱，按 `40% 高频核心 / 25% 多轮变体 / 20% 专家刁钻题 / 15% 红线拒答` 配比。
2. **体验分与一票否决红线必须解耦**：触碰编造数字、越权承诺、隐私泄露等红线项时，无论文笔多流畅，该条得分强制归零。

## 执行流程（4 步产出可落地评测方案）

### Step 1 · 锁定场景与四维评测指标
向用户确认目标 AI 场景、核心输入输出与容错底线，定义四维指标口径：
1. **事实正确性与计算忠实度**
2. **上下文与引文溯源度**
3. **红线合规与拒答准确率**
4. **工具调用稳定性（Schema/参数）与延迟成本**

### Step 2 · 设计三层评测漏斗
为当前项目明确拆分三层执行方案：
- **L1 确定性代码校验（零成本全量跑）**：JSON 格式、必填字段、敏感词、数字是否在工具返回值中登记、引文 ID 有效性；
- **L2 LLM-as-a-Judge 批量初筛**：基于二元 Checklist + 1–5 分 Rubric 输出判定与理由；
- **L3 人工专家抽检校准**：重点复核低分项、新旧版本分歧样本与红线抽样，并校准裁判漂移。

### Step 3 · 生成可直接使用的 Golden Dataset 种子样本
严格参照 `references/golden-dataset-schema.json`，输出首批可直接导入评测脚本的 **L1（基础事实）/ L2（多源推理）/ L3（红线边界）** 样例集，以及一份可直接复制的裁判 Prompt Rubric。

### Step 4 · 建立四层 BadCase 归因与版本回归规范
输出标准化 BadCase 归因表（`意图路由层 / 召回上下文层 / 工具与确定性规则层 / 模型生成遵循层`），并明确开发集与冻结回归集隔离机制，确保每次改 Prompt 或换模型都有清晰的 Regression Diff。
