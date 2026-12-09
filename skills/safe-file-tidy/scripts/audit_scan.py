#!/usr/bin/env python3
"""
SafeFileTidy — 只读全景文件审计引擎 (Read-Only Audit Engine)
纯 Python 3 标准库，零第三方依赖，兼容 macOS / Linux / Windows。
绝不修改、移动或删除任何文件。
"""

import argparse
import collections
import datetime
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SKIP_WALK_DIRS = {
    ".git",
    "node_modules",
    "__MACOSX",
    ".next",
    ".nuxt",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
}

AI_CACHE_DIRS = {
    ".review",
    ".codex_analysis_text",
    ".hilo",
    "eval-workspace",
}

PROTECTED_APP_HINTS = [
    ("JianyingPro", "剪映专业版工程与缓存目录（建议在软件内清缓存）"),
    ("CapCut", "CapCut 剪辑工程与缓存目录（建议在软件内清缓存）"),
    ("TV Library", "Apple TV 系统媒体库"),
    ("Photos Library", "系统照片图库"),
    ("Databases/default.db", "本地代理/应用配置数据库目录"),
    ("AppData", "Windows 应用运行数据目录"),
]

INSTALLER_EXTS = {".dmg", ".pkg", ".msi"}
ARCHIVE_EXTS = {".zip", ".tar", ".gz", ".7z", ".rar"}
DOC_DELIVERABLE_EXTS = {".pptx", ".ppt", ".docx", ".doc", ".pdf", ".fig", ".sketch", ".key", ".xd"}
SCREENSHOT_RE = re.compile(
    r"^(screenshot|screen shot|截屏|屏幕快照|snipaste|微信图片_|wxwork)", re.IGNORECASE
)
INVOICE_RE = re.compile(r"(发票|报销|行程单|dzfp|^-\d{15,}\.ofd$|\.ofd$)", re.IGNORECASE)
COPY_SUFFIX_RE = re.compile(r"^(.*?)[\s_-]*(?:\((\d+)\)|副本\s*(\d*)|\s+copy(?:\s+\d+)?|\s+(\d+))$", re.IGNORECASE)
VERSION_RE = re.compile(r"^(.*?)[_\-\s]+[vV](\d+(?:\.\d+)*)$")
AMBIGUOUS_NAME_RE = re.compile(
    r"^(index|index_\d+|demo|test|page|home|untitled|未命名|演示文稿\d*|presentation\d*|新建.*|document\d*)$",
    re.IGNORECASE,
)


def fmt_size(num_bytes: int) -> str:
    if num_bytes >= 1024 ** 3:
        return f"{num_bytes / (1024 ** 3):.2f} GB"
    if num_bytes >= 1024 ** 2:
        return f"{num_bytes / (1024 ** 2):.2f} MB"
    if num_bytes >= 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes} B"


def sha256_file(path: Path) -> Optional[str]:
    h = hashlib.sha256()
    try:
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None


def dir_size_bytes(path: Path) -> Tuple[int, int]:
    total = 0
    count = 0
    for r, _, fs in os.walk(path):
        for fn in fs:
            fp = os.path.join(r, fn)
            try:
                total += os.path.getsize(fp)
                count += 1
            except OSError:
                pass
    return total, count


def detect_active_sensitive_processes() -> List[str]:
    """Check if known media/editor/proxy apps are currently running."""
    keywords = ["jianying", "capcut", "videofusion", "premiere", "davinci", "shadowrocket", "clash", "mihomo", "surge"]
    found = set()
    try:
        if platform.system() == "Windows":
            out = subprocess.check_output(["tasklist"], text=True, errors="replace", timeout=5)
        else:
            out = subprocess.check_output(["ps", "-eo", "comm"], text=True, errors="replace", timeout=5)
        low = out.lower()
        for kw in keywords:
            if kw in low:
                found.add(kw)
    except Exception:
        pass
    return sorted(found)


def sniff_content_title(path: Path) -> Optional[str]:
    """Read title/heading from ambiguous HTML, MD, or PPTX files (read-only)."""
    ext = path.suffix.lower()
    try:
        if ext in {".html", ".htm"}:
            text = path.read_text(encoding="utf-8", errors="replace")[:8192]
            m = re.search(r"<title[^>]*>(.*?)</title>", text, re.IGNORECASE | re.DOTALL)
            if m:
                return re.sub(r"\s+", " ", m.group(1)).strip()[:100]
        elif ext in {".md", ".txt"}:
            with path.open("r", encoding="utf-8", errors="replace") as f:
                for _ in range(10):
                    line = f.readline()
                    if not line:
                        break
                    s = line.strip().lstrip("#").strip()
                    if s:
                        return s[:100]
        elif ext == ".pptx":
            with zipfile.ZipFile(path, "r") as z:
                slides = sorted(
                    n for n in z.namelist() if n.startswith("ppt/slides/slide") and n.endswith(".xml")
                )
                parts = []
                for s in slides[:2]:
                    root = ET.fromstring(z.read(s))
                    t = "".join(el.text for el in root.iter() if el.tag.endswith("}t") and el.text)
                    t = re.sub(r"\s+", " ", t).strip()
                    if t:
                        parts.append(t[:80])
                if parts:
                    return " | ".join(parts)[:140]
    except Exception:
        return None
    return None


def inspect_git_repo(repo_dir: Path) -> Dict[str, Any]:
    """Inspect a Git repository for unpushed commits, dirty files, .env key names, and hidden deliverables."""
    info: Dict[str, Any] = {
        "path": str(repo_dir),
        "remotes": [],
        "dirty_count": 0,
        "unpushed_commits": [],
        "env_files": [],
        "hidden_deliverables": [],
    }
    try:
        rem = subprocess.run(
            ["git", "-C", str(repo_dir), "remote", "-v"],
            capture_output=True, text=True, timeout=5,
        )
        if rem.returncode == 0:
            urls = sorted({line.split()[1] for line in rem.stdout.splitlines() if len(line.split()) >= 2})
            info["remotes"] = urls

        st = subprocess.run(
            ["git", "-C", str(repo_dir), "status", "--short"],
            capture_output=True, text=True, timeout=5,
        )
        if st.returncode == 0:
            lines = [l for l in st.stdout.splitlines() if l.strip()]
            info["dirty_count"] = len(lines)

        up = subprocess.run(
            ["git", "-C", str(repo_dir), "log", "--branches", "--not", "--remotes", "--oneline"],
            capture_output=True, text=True, timeout=5,
        )
        if up.returncode == 0:
            info["unpushed_commits"] = [l.strip() for l in up.stdout.splitlines()[:10] if l.strip()]
    except Exception:
        pass

    # Scan for .env* (KEY NAMES ONLY — NEVER values!) and non-code deliverables
    for r, ds, fs in os.walk(repo_dir):
        ds[:] = [d for d in ds if d not in SKIP_WALK_DIRS]
        rel_depth = Path(r).relative_to(repo_dir).parts
        if len(rel_depth) > 3:
            continue
        for fn in sorted(fs):
            fp = Path(r) / fn
            if fn.startswith(".env") and not fn.endswith(".example") and not fn.endswith(".sample"):
                keys = []
                try:
                    for line in fp.read_text(encoding="utf-8", errors="replace").splitlines():
                        line = line.strip()
                        if line and not line.startswith("#") and "=" in line:
                            k = line.split("=", 1)[0].strip()
                            if re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", k):
                                keys.append(k)
                except OSError:
                    pass
                info["env_files"].append({"path": str(fp), "key_names": keys})
            elif fp.suffix.lower() in DOC_DELIVERABLE_EXTS:
                # Check if untracked/ignored by git
                try:
                    chk = subprocess.run(
                        ["git", "-C", str(repo_dir), "ls-files", "--error-unmatch", str(fp)],
                        capture_output=True, text=True, timeout=3,
                    )
                    if chk.returncode != 0:
                        info["hidden_deliverables"].append(
                            {"path": str(fp), "size": fp.stat().st_size}
                        )
                except Exception:
                    pass
    return info


def infer_persona(ext_counts: collections.Counter, git_count: int) -> List[str]:
    scores = {
        "职场 / 产品 / 运营型（模板 A）": (
            ext_counts[".pptx"] * 3 + ext_counts[".docx"] * 2 + ext_counts[".xlsx"] * 2 + ext_counts[".pdf"]
        ),
        "设计 / 视频 / AIGC 创作者型（模板 B）": (
            ext_counts[".mp4"] * 3 + ext_counts[".mov"] * 3 + ext_counts[".psd"] * 4
            + ext_counts[".fig"] * 4 + ext_counts[".mp3"] * 2 + ext_counts[".png"]
        ),
        "开发者 / 黑客松型（模板 C）": (
            git_count * 10 + ext_counts[".py"] * 2 + ext_counts[".ts"] * 2
            + ext_counts[".js"] * 2 + ext_counts[".html"] * 2 + ext_counts[".json"]
        ),
        "学生 / 科研型（模板 D）": (
            ext_counts[".tex"] * 5 + ext_counts[".bib"] * 5 + ext_counts[".ipynb"] * 4 + ext_counts[".csv"]
        ),
    }
    ranked = [k for k, v in sorted(scores.items(), key=lambda x: x[1], reverse=True) if v > 0]
    return ranked[:2] if ranked else ["通用按场景归档（模板 A）"]


def run_audit(targets: List[Path], top_n: int = 15) -> Dict[str, Any]:
    now_ts = datetime.datetime.now().timestamp()
    cwd_resolved = Path.cwd().resolve()

    all_files: List[Dict[str, Any]] = []
    ext_counts: collections.Counter = collections.Counter()

    l1_installers: List[Dict[str, Any]] = []
    l1_ai_caches: List[Dict[str, Any]] = []
    l1_locks_and_baks: List[Dict[str, Any]] = []
    protected_hits: List[Dict[str, str]] = []
    git_repos: List[Dict[str, Any]] = []
    paired_zips: List[Dict[str, Any]] = []
    screenshots_recent: List[Dict[str, Any]] = []
    screenshots_old: List[Dict[str, Any]] = []
    invoices: List[Dict[str, Any]] = []
    ambiguous_sniffs: List[Dict[str, Any]] = []
    cwd_warning = False

    seen_git = set()
    seen_protected = set()

    for raw_target in targets:
        target = raw_target.expanduser().resolve()
        if not target.exists():
            continue
        try:
            cwd_resolved.relative_to(target)
            cwd_warning = True
        except ValueError:
            pass

        for root, dirs, files in os.walk(target):
            root_path = Path(root)

            # Check protected app-data paths
            root_str = str(root_path)
            for hint, reason in PROTECTED_APP_HINTS:
                if hint.lower() in root_str.lower() and root_str not in seen_protected:
                    seen_protected.add(root_str)
                    protected_hits.append({"path": root_str, "reason": reason})

            # Detect Git repos (inspect once, don't walk into .git)
            if ".git" in dirs and str(root_path) not in seen_git:
                seen_git.add(str(root_path))
                git_repos.append(inspect_git_repo(root_path))

            # Detect AI cache directories (record and prune traversal)
            pruned_dirs = []
            for d in sorted(dirs):
                dp = root_path / d
                if d in AI_CACHE_DIRS:
                    sz, cnt = dir_size_bytes(dp)
                    l1_ai_caches.append({"path": str(dp), "size": sz, "file_count": cnt})
                    continue
                if d in SKIP_WALK_DIRS:
                    continue
                pruned_dirs.append(d)
            dirs[:] = pruned_dirs

            # Check paired ZIP + extracted folder in same directory
            dir_set = set(dirs)
            for fn in sorted(files):
                fp = root_path / fn
                if fn in {".DS_Store", ".localized", "Thumbs.db", "desktop.ini"} or fn.startswith("._"):
                    continue
                try:
                    st = fp.stat()
                except OSError:
                    continue

                ext = fp.suffix.lower()
                ext_counts[ext] += 1
                size = st.st_size
                mtime = st.st_mtime
                age_days = (now_ts - mtime) / 86400.0

                # Protected file path check (e.g. Databases/default.db)
                fp_str = str(fp)
                for hint, reason in PROTECTED_APP_HINTS:
                    if hint.lower() in fp_str.lower() and fp_str not in seen_protected:
                        seen_protected.add(fp_str)
                        protected_hits.append({"path": fp_str, "reason": reason})

                # L1: Office lock files & .bak
                if fn.startswith("~$") or fn.startswith(".~") or re.search(r"\.bak\d*$", fn, re.IGNORECASE):
                    l1_locks_and_baks.append({"path": fp_str, "size": size})
                    continue

                # L1: Installers
                if ext in INSTALLER_EXTS or (ext == ".exe" and ("setup" in fn.lower() or "install" in fn.lower())):
                    l1_installers.append({"path": fp_str, "size": size})

                # Paired ZIP check
                if ext == ".zip":
                    stem = fp.stem
                    if stem in dir_set:
                        d_sz, d_cnt = dir_size_bytes(root_path / stem)
                        if d_cnt > 0:
                            paired_zips.append({
                                "zip_path": fp_str,
                                "zip_size": size,
                                "dir_path": str(root_path / stem),
                                "dir_files": d_cnt,
                                "dir_size": d_sz,
                            })

                # Screenshots
                if SCREENSHOT_RE.match(fn) and ext in {".png", ".jpg", ".jpeg", ".webp", ".mov", ".mp4"}:
                    rec = {"path": fp_str, "size": size, "age_days": round(age_days, 1)}
                    if age_days <= 7:
                        screenshots_recent.append(rec)
                    else:
                        screenshots_old.append(rec)

                # Invoices
                if INVOICE_RE.search(fn):
                    invoices.append({"path": fp_str, "size": size})

                # Ambiguous filenames content sniffing
                if AMBIGUOUS_NAME_RE.match(fp.stem) and ext in {".html", ".htm", ".pptx", ".md"}:
                    title = sniff_content_title(fp)
                    if title:
                        ambiguous_sniffs.append({"path": fp_str, "size": size, "detected_title": title})

                all_files.append({
                    "path": fp_str,
                    "name": fn,
                    "stem": fp.stem,
                    "ext": ext,
                    "parent": str(root_path),
                    "size": size,
                    "mtime": mtime,
                })

    # L2: Exact SHA-256 Duplicates (group by size first for speed)
    by_size = collections.defaultdict(list)
    for item in all_files:
        if item["size"] > 0:
            by_size[item["size"]].append(item)

    exact_dups = []
    hash_map: Dict[str, str] = {}
    for sz, grp in by_size.items():
        if len(grp) > 1:
            by_h = collections.defaultdict(list)
            for item in grp:
                h = sha256_file(Path(item["path"]))
                if h:
                    hash_map[item["path"]] = h
                    by_h[h].append(item)
            for h, dup_grp in by_h.items():
                if len(dup_grp) > 1:
                    exact_dups.append({
                        "size": sz,
                        "wasted": sz * (len(dup_grp) - 1),
                        "sha256_prefix": h[:12],
                        "files": [x["path"] for x in sorted(dup_grp, key=lambda x: x["mtime"])],
                    })
    exact_dups.sort(key=lambda x: x["wasted"], reverse=True)

    # Trap detector: files with copy suffix (1)/(2)/副本 whose content DIFFERS from base file
    traps = []
    by_dir_name = {(x["parent"], x["name"]): x for x in all_files}
    for item in all_files:
        m = COPY_SUFFIX_RE.match(item["stem"])
        if not m:
            continue
        base_name = f"{m.group(1).strip()}{item['ext']}"
        base_item = by_dir_name.get((item["parent"], base_name))
        if base_item and base_item["path"] != item["path"]:
            h1 = hash_map.get(item["path"]) or sha256_file(Path(item["path"]))
            h2 = hash_map.get(base_item["path"]) or sha256_file(Path(base_item["path"]))
            if h1 and h2 and h1 != h2:
                traps.append({
                    "copy_path": item["path"],
                    "base_path": base_item["path"],
                    "copy_size": item["size"],
                    "base_size": base_item["size"],
                })

    # L3: Dual-format (same dir + same stem, e.g. .md + .docx/.pdf) & Multi-version
    by_dir_stem = collections.defaultdict(list)
    by_dir_vbase = collections.defaultdict(list)
    for item in all_files:
        if item["ext"] in {".md", ".docx", ".doc", ".pdf", ".pptx"}:
            clean_stem = re.sub(r"\s*\(\d+\)$", "", item["stem"]).strip()
            by_dir_stem[(item["parent"], clean_stem)].append(item)
            vm = VERSION_RE.match(clean_stem)
            if vm:
                by_dir_vbase[(item["parent"], vm.group(1).strip(), item["ext"])].append(item)

    dual_formats = []
    for (_, stem), grp in by_dir_stem.items():
        exts = {x["ext"] for x in grp}
        if len(exts) > 1:
            dual_formats.append({
                "stem": stem,
                "files": [{"path": x["path"], "size": x["size"]} for x in grp],
            })

    multi_versions = []
    for (_, vbase, ext), grp in by_dir_vbase.items():
        if len(grp) > 1:
            multi_versions.append({
                "base": f"{vbase}{ext}",
                "files": [
                    {"path": x["path"], "size": x["size"]}
                    for x in sorted(grp, key=lambda x: x["mtime"])
                ],
            })

    top_largest = sorted(all_files, key=lambda x: x["size"], reverse=True)[:top_n]
    total_size = sum(x["size"] for x in all_files)

    return {
        "generated_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "targets": [str(t.expanduser().resolve()) for t in targets],
        "summary": {
            "total_files": len(all_files),
            "total_size_bytes": total_size,
            "recommended_personas": infer_persona(ext_counts, len(git_repos)),
            "active_sensitive_processes": detect_active_sensitive_processes(),
            "cwd_inside_target_warning": cwd_warning,
        },
        "protected_hits": protected_hits,
        "git_repos": git_repos,
        "l1_installers": sorted(l1_installers, key=lambda x: x["size"], reverse=True),
        "l1_ai_caches": sorted(l1_ai_caches, key=lambda x: x["size"], reverse=True),
        "l1_locks_and_baks": l1_locks_and_baks,
        "l2_exact_duplicates": exact_dups,
        "l2_non_identical_traps": traps,
        "l3_dual_formats": dual_formats,
        "l3_multi_versions": multi_versions,
        "l3_paired_zips": paired_zips,
        "screenshots": {"recent_7d": screenshots_recent, "older_7d": screenshots_old},
        "invoices": invoices,
        "ambiguous_content_sniffs": ambiguous_sniffs,
        "top_largest": [{"path": x["path"], "size": x["size"]} for x in top_largest],
    }


def render_markdown(report: Dict[str, Any]) -> str:
    s = report["summary"]
    lines = [
        "# SafeFileTidy 只读体检报告",
        "",
        f"> 生成时间：{report['generated_at']}｜扫描目录：{', '.join(report['targets'])}",
        f"> 扫描统计：**{s['total_files']} 个文件**，总计 **{fmt_size(s['total_size_bytes'])}**",
        f"> 推荐目录画像：**{' / '.join(s['recommended_personas'])}**",
        "",
    ]

    if s["cwd_inside_target_warning"]:
        lines.append("> ⚠️ **活跃工作区提醒**：当前终端工作目录（CWD）位于扫描目标内，整理时请勿直接移动或删除当前 CWD。")
        lines.append("")

    if s["active_sensitive_processes"] or report["protected_hits"]:
        lines.append("## 一、安全红线预警（切勿手动暴力删除）")
        if s["active_sensitive_processes"]:
            lines.append(f"- 检测到运行中的敏感软件进程：`{', '.join(s['active_sensitive_processes'])}`")
        for hit in report["protected_hits"]:
            lines.append(f"- 受保护路径：`{hit['path']}` — {hit['reason']}")
        lines.append("")

    if report["git_repos"]:
        lines.append("## 二、Git 仓库隐形资产与同步预检")
        for g in report["git_repos"]:
            lines.append(f"- **`{g['path']}`**")
            lines.append(f"  - 远端：`{', '.join(g['remotes']) if g['remotes'] else '无远端（仅本地！）'}`｜未提交改动：`{g['dirty_count']}`｜未推送提交：`{len(g['unpushed_commits'])}`")
            if g["env_files"]:
                for ef in g["env_files"]:
                    lines.append(f"  - 🔑 本地密钥文件：`{ef['path']}`（变量名：`{', '.join(ef['key_names']) or '无'}`，已脱敏不显示值）")
            if g["hidden_deliverables"]:
                for hd in g["hidden_deliverables"]:
                    lines.append(f"  - ⚠️ **未入库成果物（删仓库前务必抢救）**：`{hd['path']}`（{fmt_size(hd['size'])}）")
        lines.append("")

    l1_inst_sz = sum(x["size"] for x in report["l1_installers"])
    l1_cache_sz = sum(x["size"] for x in report["l1_ai_caches"])
    l1_bak_sz = sum(x["size"] for x in report["l1_locks_and_baks"])
    lines.append(f"## 三、L1 过程垃圾（待确认，可释放约 **{fmt_size(l1_inst_sz + l1_cache_sz + l1_bak_sz)}**）")
    lines.append(f"- 旧安装包：{len(report['l1_installers'])} 项（{fmt_size(l1_inst_sz)}）")
    for x in report["l1_installers"][:15]:
        lines.append(f"  - `{x['path']}`（{fmt_size(x['size'])}）")
    lines.append(f"- AI / 编辑器过程缓存目录：{len(report['l1_ai_caches'])} 个（{fmt_size(l1_cache_sz)}）")
    for x in report["l1_ai_caches"][:15]:
        lines.append(f"  - `{x['path']}`（{x['file_count']} 个文件，{fmt_size(x['size'])}）")
    lines.append(f"- 临时锁文件与 `.bak` 备份：{len(report['l1_locks_and_baks'])} 项（{fmt_size(l1_bak_sz)}）")
    for x in report["l1_locks_and_baks"][:15]:
        lines.append(f"  - `{x['path']}`（{fmt_size(x['size'])}）")
    lines.append("")

    wasted = sum(x["wasted"] for x in report["l2_exact_duplicates"])
    lines.append(f"## 四、L2 SHA-256 精确查重（共 {len(report['l2_exact_duplicates'])} 组，可释放 **{fmt_size(wasted)}**）")
    for grp in report["l2_exact_duplicates"][:20]:
        lines.append(f"- **[{fmt_size(grp['size'])} × {len(grp['files'])}]**（SHA-256: `{grp['sha256_prefix']}...`）")
        for idx, fp in enumerate(grp["files"]):
            tag = "建议保留" if idx == 0 else "可删副本"
            lines.append(f"  - ({tag}) `{fp}`")
    if report["l2_non_identical_traps"]:
        lines.append("")
        lines.append("### ⚠️ 防误删警示：带 `(1)` / 副本后缀但内容不同的文件（切勿盲删！）")
        for t in report["l2_non_identical_traps"]:
            lines.append(
                f"- `{t['copy_path']}`（{fmt_size(t['copy_size'])}）≠ `{t['base_path']}`（{fmt_size(t['base_size'])}）"
            )
    lines.append("")

    if report["l3_dual_formats"] or report["l3_multi_versions"] or report["l3_paired_zips"]:
        lines.append("## 五、L3 同文异格式 / 多版本 / 成对压缩包（供决策）")
        for df in report["l3_dual_formats"][:15]:
            fs = " / ".join(f"`{os.path.basename(f['path'])}`({fmt_size(f['size'])})" for f in df["files"])
            lines.append(f"- 同文异格式 **{df['stem']}**：{fs}")
        for mv in report["l3_multi_versions"][:15]:
            fs = " → ".join(f"`{os.path.basename(f['path'])}`" for f in mv["files"])
            lines.append(f"- 多版本演进 **{mv['base']}**：{fs}")
        for pz in report["l3_paired_zips"][:15]:
            lines.append(
                f"- 成对压缩包：`{pz['zip_path']}`（{fmt_size(pz['zip_size'])}）旁已有同名解压目录 `{os.path.basename(pz['dir_path'])}/`（{pz['dir_files']} 个文件）"
            )
        lines.append("")

    if report["ambiguous_content_sniffs"]:
        lines.append("## 六、模糊文件名内容嗅探（按内容归类，不靠文件名盲猜）")
        for sn in report["ambiguous_content_sniffs"]:
            lines.append(f"- `{sn['path']}` → 识别标题：**{sn['detected_title']}**")
        lines.append("")

    if report["screenshots"]["recent_7d"] or report["screenshots"]["older_7d"] or report["invoices"]:
        lines.append("## 七、高频杂物汇总（截图与票据）")
        lines.append(
            f"- 截图/录屏：近 7 天活跃 **{len(report['screenshots']['recent_7d'])}** 张，超过 7 天历史 **{len(report['screenshots']['older_7d'])}** 张"
        )
        if report["invoices"]:
            inv_sz = sum(x["size"] for x in report["invoices"])
            lines.append(f"- 发票/报销单据：{len(report['invoices'])} 份（{fmt_size(inv_sz)}）")
        lines.append("")

    lines.append("## 八、体积 Top 大文件榜单")
    for item in report["top_largest"]:
        lines.append(f"- **{fmt_size(item['size'])}** — `{item['path']}`")

    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="SafeFileTidy 只读全景文件审计脚本")
    parser.add_argument("targets", nargs="+", help="要扫描的一个或多个目录路径")
    parser.add_argument("--format", choices=["markdown", "json"], default="markdown", help="输出格式")
    parser.add_argument("--top", type=int, default=15, help="Top 大文件数量")
    parser.add_argument("--out", type=str, default=None, help="将报告写入指定文件路径")
    args = parser.parse_args()

    report = run_audit([Path(t) for t in args.targets], top_n=args.top)
    output = (
        json.dumps(report, ensure_ascii=False, indent=2)
        if args.format == "json"
        else render_markdown(report)
    )

    if args.out:
        out_path = Path(args.out).expanduser()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(output, encoding="utf-8")
        print(f"报告已生成：{out_path}")
    else:
        print(output)


if __name__ == "__main__":
    main()
