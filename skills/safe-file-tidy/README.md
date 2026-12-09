# SafeFileTidy — 安全文件整理师（Agent Skill）

> 一套专为 AI Agent 打造的**防误删、内容感知、SHA-256 精确查重、全程可一键回滚**的个人与项目文件整理工作流（跨平台支持 macOS / Windows，纯 Python 标准库零依赖）。

---

## 一、为什么需要 SafeFileTidy？（真实痛点）

大多数“文件整理 Prompt”只做一件事：按后缀把 `.pdf`、`.png`、`.mp4` 扔进对应文件夹。但真实办公与开发场景下，这种粗暴整理极易引发 **5 类高危翻车**：

1. **误删运行中软件的本地数据库/工程目录**：把剪辑软件工程库、网络代理配置目录、媒体库当普通文件夹删掉，直接导致软件报错或数据丢失。
2. **把代码仓库当“中间产物”删掉，顺带删光最新汇报 PPT**：很多开发者/PM 习惯把路演 PPT、设计稿或 `.env` 密钥直接放在项目目录下，这些文件并不在 Git 里。
3. **按文件名盲删 `(1)` 副本，误删修改后的最新版**：同名加 `(1)` 的文件经常内容已经不同，单靠文件名判断极易误删。
4. **面对 `index.html`、`演示文稿1.pptx` 无法正确归类**：不看内容只看文件名，结果归完类依然一团糟。
5. **整理完后悔了没法撤回**：批量移动上百个文件后，想恢复原状几乎不可能。

---

## 二、5 大核心工程创新

| 创新能力 | 传统整理 Prompt | SafeFileTidy Skill |
| :--- | :--- | :--- |
| **进程感知防误删** | 无检测，容易误删软件目录 | 检查活跃进程并内置软件数据红线，缓存改引导 App 内清理 |
| **Git 隐形资产预检** | 只管删/移整个目录 | 自动检测未 push 提交、`.env` 变量名（不泄露值）及仓库内非代码文档 |
| **内容优先分类** | 仅靠文件名和扩展名 | 自动嗅探模糊 HTML `<title>`、PPTX 扉页、MD 首标题识别真实归属 |
| **4 级风险 + SHA-256 查重** | 凭文件名猜重复，风险高 | 字节级哈希校验 + 专门标注“同名不同内容陷阱文件” + 4 级确认闸门 |
| **零覆盖 + 一键回滚** | 覆盖风险大、无法撤回 | 默认 `--dry-run` 预演、撞名自动重命名、`undo_manifest.json` 100% 原路撤回 |

---

## 三、整体工作流架构

```mermaid
flowchart LR
    A["Phase 0: 红线预检与画像探测"] --> B["Phase 1: audit_scan.py 只读全景体检"]
    B --> C["Phase 2: 4 级风险清单人类拍板"]
    C --> D["Phase 3: safe_apply.py 预演 -> 执行 + 写撤销日志"]
    D --> E["Phase 4: 空间收益与目录地图验收"]
    D -. "随时反悔" .-> F["safe_apply.py --undo 一键原路回滚"]
```

---

## 四、目录结构

```text
safe-file-tidy/
├── SKILL.md                         # 标准 Agent Skill 主定义（含 5 步 SOP）
├── README.md                        # 项目说明与快速上手指南
├── scripts/
│   ├── audit_scan.py                # 零依赖只读审计引擎（SHA-256/Git/缓存/内容嗅探）
│   └── safe_apply.py                # 安全执行引擎（预演/零覆盖移动/暂存删除/一键回滚）
├── references/
│   ├── safety-guardrails.md         # 工程安全红线与 4 级风险判定标准
│   └── taxonomy-templates.md        # 4 类人群通用目录模板 + 桌面高发杂物整理规则
└── examples/
    └── create_demo_mess.py          # 脱敏沙盒生成器（10 秒零风险体验全流程）
```

---

## 五、10 秒零风险快速体验（沙盒演练）

无需拿自己的真实工作目录冒险，直接运行附带的脱敏沙盒脚本即可体验完整闭环：

```bash
# 1. 在临时目录生成逼真的“灾难级乱桌面”（含陷阱副本、AI缓存、带未推送提交与隐形PPT的Git仓库等）
python3 examples/create_demo_mess.py /tmp/safe-file-tidy-demo

# 2. 运行只读全景审计，查看报告
python3 scripts/audit_scan.py /tmp/safe-file-tidy-demo --format markdown

# 3. 预演 & 执行整理计划，生成撤销清单
python3 scripts/safe_apply.py --plan /tmp/safe-file-tidy-demo/sample_plan.json --dry-run
python3 scripts/safe_apply.py --plan /tmp/safe-file-tidy-demo/sample_plan.json --execute --manifest /tmp/safe-file-tidy-demo/undo.json

# 4. 一键原路回滚，验证 100% 无损恢复
python3 scripts/safe_apply.py --undo /tmp/safe-file-tidy-demo/undo.json --execute
```

---

## 六、安装为 Agent Skill

将 `safe-file-tidy/` 文件夹复制到你的 Agent 全局 Skills 目录即可自动发现：

- **Antigravity**：`~/.gemini/config/skills/safe-file-tidy/`
- **通用 `.agents` 生态**：`~/.agents/skills/safe-file-tidy/`

安装后，在任意对话中只需说：
> “帮我用 `safe-file-tidy` 扫描并整理一下我的桌面和下载目录，先出报告不要直接删。”

---

## 七、隐私与安全说明

- 脚本全部基于 **Python 3 标准库** 编写，**无需联网、不上传任何文件内容、不打印 `.env` 密钥值**；
- `audit_scan.py` 为纯只读操作，不会修改任何文件；
- `safe_apply.py` 默认处于预演模式，必须显式传入 `--execute` 才会执行移动，永久删除需额外传入 `--allow-delete`。
