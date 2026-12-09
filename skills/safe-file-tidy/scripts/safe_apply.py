#!/usr/bin/env python3
"""
SafeFileTidy — 安全执行与一键回滚引擎 (Safe Apply & Undo Engine)
纯 Python 3 标准库，零第三方依赖，跨平台支持 macOS / Linux / Windows。

核心保障：
1. 默认处于 --dry-run 预演模式，必须显式传入 --execute 才会改动文件；
2. 移动操作永不静默覆盖（撞名自动追加 _2, _3）；
3. 每次执行自动生成 undo_manifest.json，随时可用 --undo 100% 原路撤回；
4. 内置敏感路径与当前 CWD 保护拦截，拒绝误伤系统目录或当前工作区；
5. 永久删除需显式传入 --allow-delete，否则强制走暂存区（可回滚）。
"""

import argparse
import datetime
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

FORBIDDEN_DELETE_NAMES = {
    ".ssh",
    ".gnupg",
    ".aws",
    ".kube",
    ".config",
    ".gemini",
    ".claude",
    "Library",
    "System",
    "Windows",
    "Program Files",
    "JianyingPro",
    "CapCut",
    "TV Library.tvlibrary",
    "Photos Library.photoslibrary",
}

METADATA_ONLY = {".DS_Store", ".localized", "Thumbs.db", "desktop.ini"}


def is_protected(path: Path) -> Optional[str]:
    resolved = path.expanduser().resolve()
    cwd = Path.cwd().resolve()
    home = Path.home().resolve()

    if resolved == home or resolved == resolved.anchor or str(resolved) == "/":
        return f"禁止操作根目录或用户主目录：{resolved}"
    if resolved == cwd:
        return f"禁止移动/删除当前活跃工作目录（CWD）：{resolved}"
    try:
        cwd.relative_to(resolved)
        return f"目标路径包含当前活跃工作目录（CWD），拒绝操作：{resolved}"
    except ValueError:
        pass
    for part in resolved.parts:
        if part in FORBIDDEN_DELETE_NAMES:
            return f"命中受保护目录红线（{part}）：{resolved}"
    return None


def resolve_non_colliding_path(dst_dir: Path, filename: str) -> Path:
    candidate = dst_dir / filename
    if not candidate.exists():
        return candidate
    stem = candidate.stem
    suffix = candidate.suffix
    idx = 2
    while True:
        alt = dst_dir / f"{stem}_{idx}{suffix}"
        if not alt.exists():
            return alt
        idx += 1


def has_real_files(dir_path: Path) -> List[str]:
    leftovers = []
    for r, _, fs in os.walk(dir_path):
        for fn in fs:
            if fn in METADATA_ONLY or fn.startswith("._"):
                continue
            leftovers.append(os.path.join(r, fn))
    return leftovers


def apply_plan(
    plan_path: Path,
    execute: bool,
    allow_delete: bool,
    manifest_out: Optional[Path],
) -> None:
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    actions: List[Dict[str, Any]] = plan.get("actions", [])
    staging_root = Path(
        plan.get(
            "staging_dir",
            str(plan_path.parent / f"Pending_Delete_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"),
        )
    ).expanduser()

    mode_label = "EXECUTE（正式执行）" if execute else "DRY-RUN（仅预演，不修改文件）"
    print(f"=== SafeFileTidy {mode_label} | 共 {len(actions)} 条动作 ===")

    undo_records: List[Dict[str, str]] = []
    stats = {"moved": 0, "staged": 0, "deleted": 0, "cleaned_dirs": 0, "skipped": 0, "blocked": 0}

    for idx, act in enumerate(actions, 1):
        op = act.get("op")
        src = Path(act["src"]).expanduser()

        guard_msg = is_protected(src)
        if guard_msg:
            print(f"  [{idx}] BLOCKED: {guard_msg}")
            stats["blocked"] += 1
            continue

        if not src.exists():
            print(f"  [{idx}] SKIP (不存在): {src}")
            stats["skipped"] += 1
            continue

        if op == "move":
            dst_dir = Path(act["dst_dir"]).expanduser()
            new_name = act.get("new_name") or src.name
            final_dst = resolve_non_colliding_path(dst_dir, new_name)
            if src.resolve() == final_dst.resolve():
                print(f"  [{idx}] SKIP (已在目标位置): {src}")
                stats["skipped"] += 1
                continue
            print(f"  [{idx}] MOVE: {src}  -->  {final_dst}")
            if execute:
                dst_dir.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), str(final_dst))
                undo_records.append({"op": "move", "from": str(src), "to": str(final_dst)})
            stats["moved"] += 1

        elif op == "stage_delete":
            final_dst = resolve_non_colliding_path(staging_root, src.name)
            print(f"  [{idx}] STAGE_DELETE: {src}  -->  {final_dst}")
            if execute:
                staging_root.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), str(final_dst))
                undo_records.append({"op": "stage_delete", "from": str(src), "to": str(final_dst)})
            stats["staged"] += 1

        elif op == "delete":
            if not allow_delete:
                print(f"  [{idx}] BLOCKED_DELETE (未开启 --allow-delete，跳过永久删除): {src}")
                stats["blocked"] += 1
                continue
            print(f"  [{idx}] DELETE: {src}")
            if execute:
                if src.is_dir():
                    shutil.rmtree(src)
                else:
                    src.unlink()
            stats["deleted"] += 1

        elif op == "cleanup_empty":
            if not src.is_dir():
                stats["skipped"] += 1
                continue
            leftovers = has_real_files(src)
            if leftovers and not execute:
                print(f"  [{idx}] CLEANUP_EMPTY (预演：执行前置移动后若无残留将删除): {src}")
                stats["cleaned_dirs"] += 1
                continue
            if leftovers:
                print(f"  [{idx}] BLOCKED_CLEANUP (仍有 {len(leftovers)} 个真实文件残留，拒绝删除): {src}")
                stats["blocked"] += 1
                continue
            print(f"  [{idx}] CLEANUP_EMPTY: {src}")
            if execute:
                shutil.rmtree(src)
            stats["cleaned_dirs"] += 1

        else:
            print(f"  [{idx}] SKIP (未知操作 {op})")
            stats["skipped"] += 1

    if execute and undo_records:
        m_path = manifest_out or (plan_path.parent / "undo_manifest.json")
        m_path = m_path.expanduser()
        m_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "created_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "plan_source": str(plan_path),
            "records": undo_records,
        }
        m_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n✅ 撤销清单已保存：{m_path}（随时可用 --undo 一键原路撤回）")

    print(
        f"\n汇总：移动 {stats['moved']} | 暂存删除 {stats['staged']} | 永久删除 {stats['deleted']} "
        f"| 清理空目录 {stats['cleaned_dirs']} | 跳过 {stats['skipped']} | 拦截 {stats['blocked']}"
    )


def undo_manifest(manifest_path: Path, execute: bool) -> None:
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    records: List[Dict[str, str]] = data.get("records", [])
    mode_label = "EXECUTE（正式回滚）" if execute else "DRY-RUN（回滚预演）"
    print(f"=== SafeFileTidy UNDO {mode_label} | 共 {len(records)} 条记录 ===")

    restored = 0
    skipped = 0
    for idx, rec in enumerate(reversed(records), 1):
        current = Path(rec["to"])
        original = Path(rec["from"])
        if not current.exists():
            print(f"  [{idx}] SKIP (目标已不存在): {current}")
            skipped += 1
            continue
        final_orig = original if not original.exists() else resolve_non_colliding_path(original.parent, original.name)
        print(f"  [{idx}] RESTORE: {current}  -->  {final_orig}")
        if execute:
            final_orig.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(current), str(final_orig))
        restored += 1

    print(f"\n回滚汇总：恢复 {restored} 项 | 跳过 {skipped} 项")


def main() -> None:
    parser = argparse.ArgumentParser(description="SafeFileTidy 安全执行与一键回滚脚本")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--plan", type=str, help="JSON 执行计划路径")
    group.add_argument("--undo", type=str, help="撤销清单 undo_manifest.json 路径")

    parser.add_argument("--dry-run", action="store_true", help="仅预演，不实际改动文件（默认行为）")
    parser.add_argument("--execute", action="store_true", help="确认正式执行")
    parser.add_argument("--allow-delete", action="store_true", help="允许执行永久删除动作（默认拦截）")
    parser.add_argument("--manifest", type=str, default=None, help="指定 undo_manifest.json 输出路径")
    args = parser.parse_args()

    execute = bool(args.execute) and not bool(args.dry_run)
    if args.plan:
        apply_plan(
            plan_path=Path(args.plan).expanduser(),
            execute=execute,
            allow_delete=bool(args.allow_delete),
            manifest_out=Path(args.manifest).expanduser() if args.manifest else None,
        )
    else:
        undo_manifest(Path(args.undo).expanduser(), execute=execute)


if __name__ == "__main__":
    main()
