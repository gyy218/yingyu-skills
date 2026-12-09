# Yingyu's Skills · 中文 AI 产品经理与全栈创作 Agent Skill 库

> 个人主页：[https://yingyu.dev/#skills](https://yingyu.dev/#skills)

本仓库收录两类真实可用、遵循开放 Agent Skills 标准（`SKILL.md`）的实战技能：
1. **★ 原创自研（4 个）**：在短视频制作、小红书创作流与本地资产治理等真实项目中从 0 到 1 编写并跑通验证（含 Python / Swift 脚本与 HTML 模板）。
2. **✦ 开源二创（6 个）**：严格遵循 **MIT 开源协议**，基于全球高星开源仓库（`phuryn/pm-skills`、`landedjobs/ai-job-hunt-os`、`obra/superpowers`、`coreyhaines31/marketingskills`）深度中文化与 AI 产品经理工作流定制，完整保留上游版权与署名（详见 [THIRD_PARTY_LICENSES.md](./THIRD_PARTY_LICENSES.md)）。

---

## 技能目录

### ★ 原创自研（4 个）

| Skill | 适用场景 | 核心资产 |
|---|---|---|
| [`safe-file-tidy`](./skills/safe-file-tidy/SKILL.md) | 个人/项目文件盘点、SHA-256 去重与安全回滚归档 | `audit_scan.py`、`safe_apply.py`、安全红线手册 |
| [`plush-video-studio`](./skills/plush-video-studio/SKILL.md) | 萌宠反差短剧 & 实体门店 100% 真菜同框营销视频 | `audit_media.py`、`burn_subtitles.py`、`make_covers.py`、`render_bgm.swift` |
| [`xhs-tutorial-playbook`](./skills/xhs-tutorial-playbook/SKILL.md) | 小红书 AI 干货 4 维选题门禁与逐字口播分镜稿 | 6 份方法论手册 + 2 套零依赖 HTML 演示卡片模板 |
| [`xhs-publish-assistant`](./skills/xhs-publish-assistant/SKILL.md) | 小红书「聊完即发」草稿填表与人工确认防封流 | `prepare_publish_pack.py` + 创作后台表单 SOP |

### ✦ MIT 合规二创 · 中文 AI PM 与求职套件（6 个）

| Skill | 适用场景 | 合规二创来源（MIT） |
|---|---|---|
| [`ai-pm-resume-polish`](./skills/ai-pm-resume-polish/SKILL.md) | AI 产品/产运简历精修、执行转产品语言与防空洞体检 | Adapted from [`phuryn/pm-skills`](https://github.com/phuryn/pm-skills) |
| [`ai-pm-interview-prep`](./skills/ai-pm-interview-prep/SKILL.md) | 大厂 AI 产品四维高压模拟面试官与复盘报告 | Adapted from [`landedjobs/ai-job-hunt-os`](https://github.com/landedjobs/ai-job-hunt-os) |
| [`ai-pm-discovery`](./skills/ai-pm-discovery/SKILL.md) | AI 需求穿透三问、概率/确定性边界拆解与 20 题竞品盲测 | Adapted from [`phuryn/pm-skills`](https://github.com/phuryn/pm-skills) |
| [`ai-eval-designer`](./skills/ai-eval-designer/SKILL.md) | AI 三层评测漏斗、L1–L3 Golden Dataset JSON 模板与归因 | Adapted from [`phuryn/pm-skills`](https://github.com/phuryn/pm-skills) |
| [`vibe-pm-guardrails`](./skills/vibe-pm-guardrails/SKILL.md) | 非技术 PM 的 Vibe Coding 四道防改崩工程护栏与上线五查 | Adapted from [`obra/superpowers`](https://github.com/obra/superpowers) |
| [`ai-launch-growth`](./skills/ai-launch-growth/SKILL.md) | AI 产品上线算力毛利底账、定价选型与冷启动转化诊断 | Adapted from [`coreyhaines31/marketingskills`](https://github.com/coreyhaines31/marketingskills) |

---

## 快速安装使用

兼容 **Antigravity / Claude Code / Cursor / Codex / Gemini CLI** 等支持 `SKILL.md` 的 AI 编程助手：

```bash
git clone https://github.com/gyy218/yingyu-skills.git

# 按需复制任意 Skill 到你的本地技能目录（示例：Antigravity / Claude Code）
cp -r yingyu-skills/skills/ai-pm-resume-polish ~/.gemini/config/skills/
# 或
cp -r yingyu-skills/skills/ai-pm-resume-polish ~/.claude/skills/
```

安装完成后，直接在对话里提及 Skill 名称或对应任务场景即可激活使用。
