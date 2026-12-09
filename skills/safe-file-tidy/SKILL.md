---
name: safe-file-tidy
description: >-
  安全、可回滚、防误删的个人与项目文件盘点、查重与归档工作流。当用户需要整理桌面、下载、文稿或素材目录，
  清理旧安装包与 AI 过程缓存，执行 SHA-256 精确去重，或在删除旧项目前检查 Git 未推送提交与隐形文档资产时激活。
  Always audit read-only first, enforce process-aware and Git asset guardrails, require user confirmation before deleting, and support reversible moves with undo manifests.
---

# SafeFileTidy — 安全文件盘点、查重与归档工作流

> 核心原则：**先只读体检，绝不盲猜文件名，永不静默覆盖，所有移动均可一键回滚。**

---

## 何时激活本 Skill

- 用户希望梳理、汇总、去重或归档桌面（Desktop）、下载（Downloads）、文稿（Documents）、视频/设计素材库等杂乱目录；
- 用户不确定某些旧项目、大文件夹、软件数据目录或隐藏文件能否安全删除；
- 用户希望建立一套长期好维护的扁平目录体系，而不是按文件后缀粗暴堆砌。

---

## 标准 5 步执行流程（SOP）

### Step 0：红线预检与用户画像探测（动手前必做）

开始前先阅读 [安全红线清单](./references/safety-guardrails.md)，严格遵守以下铁律：
1. **活跃工作区保护**：检查当前终端工作目录（CWD），绝不在会话中途直接移动或删除当前绑定的工作目录，避免后续命令失联。
2. **运行中软件数据保护**：扫描活跃进程，遇到正在运行软件的数据目录（视频剪辑工程/缓存、网络代理数据库、媒体库、云同步数据库等），**禁止在文件管理器或命令行直接删除**，改引导用户在对应 App 内安全清理缓存。
3. **隐藏配置保护**：`.` 开头的配置与密钥（如 `.ssh`、`.zshrc`、`.config`、AI 客户端配置等）默认只读不删；如用户觉得视觉杂乱，提示用系统快捷键隐藏（macOS：`Cmd + Shift + .`）。
4. **30 秒画像探测**：依据扫描到的高频文件特征，匹配 [通用目录模板库](./references/taxonomy-templates.md) 中最贴合的 1 套或组合模板，向用户简短确认目录风格。

---

### Step 1：只读全景审计（绝不先删改任何文件）

运行零依赖只读审计脚本，生成结构化体检报告：

```bash
python3 ./scripts/audit_scan.py ~/Desktop ~/Downloads ~/Documents --format markdown --out audit_report.md
```

审计脚本会自动完成以下检测（全部只读，零副作用）：
- **目录体积与大文件 Top 15 榜单**：快速锁定“幽灵大文件”（旧录屏、镜像、大素材包、本地模型权重）；
- **L1 过程垃圾**：旧安装包（`.dmg`/`.pkg`/`.exe`/`.msi`）、AI 工具缓存（`.review`、`.codex_analysis_text`、`.hilo`、`eval-workspace`）、`.bak` 备份、0 KB Office/WPS 临时锁文件（`~$*`/`.~*`）；
- **L2 SHA-256 字节级精确重复**：先按大小分组再算哈希，**明确区分“100% 字节一致的副本”与“带 `(1)`/`副本` 但内容已被修改的陷阱文件”**；
- **L3 多版本 / 同文异格式 / 成对压缩包**：识别同名 `.docx`+`.md`、`v0.x`/`v1.x` 演进稿，以及 `foo.zip` 与旁边已解压的 `foo/`；
- **Git 仓库隐形资产预检**：检查未提交改动、未 push commit、未入库的 `.env*` 密钥（仅输出变量名，严禁打印密钥值！），以及**藏在代码目录内/外层的最新 PPT、文档与设计稿**；
- **模糊文件名内容嗅探**：自动读取 `index.html` 的 `<title>`、`演示文稿*.pptx` 的前两页标题、通用 `.md` 首行标题，按真实内容而非文件名分类。

---

### Step 2：人类确认闸门（Human-in-the-Loop）

将体检报告与建议归档方案呈现给用户，明确拆分以下 4 级决策，**未经用户明确同意，严禁执行删除操作**：

| 风险级别 | 类型 | 默认处理建议 |
| :---: | :--- | :--- |
| **L1** | 安装包、AI 过程缓存、`.bak`、0 KB 锁文件 | 列出清单和释放体积，经确认后直接清理 |
| **L2** | SHA-256 100% 字节一致的重复副本 | 指明“保留哪份、删哪份”，经确认后删除冗余副本 |
| **L3** | 同文异格式、新旧版本、成对 zip、不同内容 `(1)` | 默认**不删**，由用户选择“仅留最新”或“统一收进 `旧版存档/`” |
| **L4** | 大视频、素材包、吃灰 PDF、代码项目 | 结合“是否二次编辑 / 是否入作品集 / Git 是否已同步”给建议，由用户拍板 |

对于用户暂未拍板但又不想留在主目录的疑似冗余项，统一移入 `待确认可删/` 暂存区。

---

### Step 3：安全执行与可回滚归档

根据用户确认后的方案生成 JSON 动作计划 `plan.json`，**先预演（`--dry-run`），再正式执行（`--execute`）**：

```bash
# 1. 预演检查（不改动任何文件）
python3 ./scripts/safe_apply.py --plan plan.json --dry-run

# 2. 正式执行并自动生成撤销清单 undo_manifest.json
python3 ./scripts/safe_apply.py --plan plan.json --execute --manifest undo_manifest.json
```

执行阶段强制遵循：
- **零静默覆盖**：目标路径已存在同名文件时自动加 `_2`、`_3` 后缀；
- **全程可回滚**：所有移动和暂存删除操作都会记录到 `undo_manifest.json`，用户随时可一键撤回：
  ```bash
  python3 ./scripts/safe_apply.py --undo undo_manifest.json --execute
  ```
- **受保护路径拦截**：脚本内置保护检查，拒绝删除/移动系统敏感目录或当前 CWD；
- **扁平化归档**：参照 [通用目录模板库](./references/taxonomy-templates.md) 将多层套娃压平至 2～3 层；
- **零残留空壳清理**：仅在确认旧目录内已无任何真实非隐藏文件后，才移除空目录。

---

### Step 4：验收交付与维护建议

执行完毕后必须做一次收尾核验并输出简明战报：
1. **清理收益**：共清理文件数、释放总空间（MB/GB）、各主目录最新体积；
2. **最终目录地图**：列出整理后的顶层与二级目录结构；
3. **留存与注意事项**：明确提示未动的受保护目录、`待确认可删/` 位置，以及撤销清单路径；
4. **3 条轻维护习惯**：桌面只放本周活跃项、下载当临时中转站、正式沉淀进文稿对应大类。

---

## 参考资料与脚本索引

- 只读盘点脚本：[scripts/audit_scan.py](./scripts/audit_scan.py)
- 安全执行与一键回滚脚本：[scripts/safe_apply.py](./scripts/safe_apply.py)
- 安全红线与防误删规范：[references/safety-guardrails.md](./references/safety-guardrails.md)
- 全人群通用目录模板：[references/taxonomy-templates.md](./references/taxonomy-templates.md)
