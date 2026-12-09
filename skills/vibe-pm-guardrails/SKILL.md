---
name: vibe-pm-guardrails
description: >-
  专为非技术背景产品经理与独立创作者打造的 Vibe Coding 防改崩工程护栏 Skill。基于 MIT 开源项目
  obra/superpowers (verification-before-completion / writing-plans) 深度二创改造：用极轻量的「不做清单、
  单次单点改动、三要素报障、Git 存档验收与公网上线五查」防止 AI 写代码改到第三轮彻底改崩。
metadata:
  author: yingyu
  adapted_from: obra/superpowers (verification-before-completion, writing-plans)
  upstream_license: MIT
  version: "1.0.0"
---

# 非技术 PM 的 Vibe Coding 防改崩护栏 (`vibe-pm-guardrails`)

> **开源二创说明**：本 Skill 基于 Jesse Vincent 开源的 `obra/superpowers`（`verification-before-completion` 与 `writing-plans`，MIT 协议）进行深度精简与中文产品经理场景定制，保留上游 MIT 许可与署名。

## 适用场景

- 非研发背景的产品经理用 AI Coding 工具（Antigravity / Cursor / Claude Code）从 0 到 1 搭建原型、黑客松项目或个人主页；
- 经常遇到“前二十分钟进度飞快，改到第三轮修好一个按钮却把整个页面改白屏”；
- 准备把本地 `localhost` 项目推上 Vercel 或云服务器公网展示。

## 四道不可妥协的工程护栏

### 护栏 1 · 开局先立「不做清单」（Plan Before Code）
在生成第一行代码前，必须先用 5 行以内对齐：
- **核心场景**：用户打开页面前 10 秒唯一要跑通的主动作；
- **本轮必做 3 件事**；
- **明确绝不做（Not-Do）**：如暂不做复杂登录、不引重框架、不擅自重构未提及模块。

### 护栏 2 · 每次只动一个单一目标（Atomic Change）
- 拒绝把 5 个不相关改动打包在一条指令里发出；
- 动刀核心交互或公共样式前，先用 2 句话说明**准备改哪几个文件、哪段逻辑、确认不影响哪些既有功能**，再执行修改。

### 护栏 3 · 证据先于宣称（Evidence Before Completion）
继承自 `obra/superpowers` 的铁律：**未运行新鲜校验之前，严禁宣称“已修好 / 已完成”**：
- 改完 JS/HTML/TS 必须先跑语法/构建检查（如 `node --check` / `npm run build`）；
- 改完 UI 或交互必须在真实浏览器验证主路径与控制台 `0 errors`；
- 遇到 Bug 连改两轮仍无效时立刻喊停，先打印中间状态定位真相，禁止盲改第三轮。

### 护栏 4 · Git 单机游戏存档 + 上线五查
- 每跑通一个满意小里程碑，立刻提醒执行 `git commit` 留可一秒回滚的存档点；
- 推公网前强制逐条过完 `references/pre-launch-checklist.md`（媒体体积、大小写路径、私密文件 `.gitignore`/`.vercelignore` 隔离、HTTPS 混入检查、手机端实测）。
