#!/usr/bin/env python3
"""
SafeFileTidy — 100% 脱敏演示沙盒生成器 (Demo Sandbox Generator)
在指定临时目录中一键生成逼真的“灾难级乱桌面”，供评委体验或录制演示视频使用，零隐私风险。
"""

import argparse
import json
import os
import shutil
import subprocess
import time
import zipfile
from pathlib import Path


def make_minimal_pptx(path: Path, title_text: str) -> None:
    """Create a valid minimal .pptx containing slide1.xml with title_text."""
    slide_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        "<p:cSld><p:spTree><p:sp><p:txBody><a:p><a:r>"
        f"<a:t>{title_text}</a:t>"
        "</a:r></a:p></p:txBody></p:sp></p:spTree></p:cSld></p:sld>"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("ppt/slides/slide1.xml", slide_xml)


def create_demo(root: Path) -> None:
    if root.exists():
        shutil.rmtree(root)
    desktop = root / "Desktop"
    downloads = root / "Downloads"
    docs = root / "Documents"
    for d in [desktop, downloads, docs]:
        d.mkdir(parents=True, exist_ok=True)

    # 1. L1 Old Installers
    (downloads / "SampleEditor-2.1.0-arm64.dmg").write_bytes(b"DMG_PAYLOAD" * 20000)
    (downloads / "SampleEditor-2.1.0-arm64 (1).dmg").write_bytes(b"DMG_PAYLOAD" * 20000)

    # 2. L2 Exact SHA-256 Duplicates
    img_bytes = b"\x89PNG\r\n\x1a\n" + (b"POSTER_PIXEL_DATA" * 4000)
    (desktop / "Campaign_Banner.png").write_bytes(img_bytes)
    (downloads / "Campaign_Banner_copy.png").write_bytes(img_bytes)

    # 3. Anti-mistake TRAP: same name with (1) but DIFFERENT content!
    (downloads / "Quarterly_Report.txt").write_text("Q3 Draft Report - v1 initial numbers\n", encoding="utf-8")
    (downloads / "Quarterly_Report (1).txt").write_text(
        "Q3 Final Report - v2 APPROVED BY DIRECTOR (DO NOT DELETE)\n", encoding="utf-8"
    )

    # 4. L3 Dual-format & Multi-version
    (desktop / "Architecture_Spec.md").write_text("# Architecture Spec\nCore workflow details.\n", encoding="utf-8")
    (desktop / "Architecture_Spec.docx").write_bytes(b"DOCX_PLACEHOLDER_CONTENT" * 50)
    (desktop / "Product_Plan_v1.0.md").write_text("# Product Plan v1.0\nEarly draft.\n", encoding="utf-8")
    (desktop / "Product_Plan_v2.0.md").write_text("# Product Plan v2.0\nFinal updated version.\n", encoding="utf-8")

    # 5. L1 AI Caches, .bak, and 0 KB Office lock files
    review_dir = desktop / "Work_Drafts" / ".review"
    review_dir.mkdir(parents=True, exist_ok=True)
    for i in range(1, 6):
        (review_dir / f"pdf-0{i}.txt").write_text(f"AI page review cache {i}\n" * 200, encoding="utf-8")
    (desktop / "Work_Drafts" / "~$Architecture_Spec.docx").write_bytes(b"")
    (desktop / "Work_Drafts" / "app.js.bak3").write_text("// old backup\n", encoding="utf-8")

    # 6. Paired ZIP + already-extracted directory
    extracted = downloads / "Brand_Icons"
    extracted.mkdir(parents=True, exist_ok=True)
    (extracted / "logo_light.svg").write_text('<svg id="light" viewBox="0 0 24 24"></svg>', encoding="utf-8")
    (extracted / "logo_dark.svg").write_text('<svg id="dark" viewBox="0 0 24 24"></svg>', encoding="utf-8")
    with zipfile.ZipFile(downloads / "Brand_Icons.zip", "w") as z:
        z.write(extracted / "logo_light.svg", "Brand_Icons/logo_light.svg")
        z.write(extracted / "logo_dark.svg", "Brand_Icons/logo_dark.svg")

    # 7. Ambiguous filenames requiring Content-First Sniffing
    (desktop / "index.html").write_text(
        "<!doctype html><html><head><title>Project Nova — Product Launch Portal</title></head><body></body></html>",
        encoding="utf-8",
    )
    make_minimal_pptx(downloads / "演示文稿1.pptx", "2026 CompanyA 年度产品路线图评审汇报")

    # 8. Screenshots (recent <=7d vs old >7d) & Invoice
    recent_shot = desktop / "Screenshot 2026-11-25 at 10.00.00.png"
    recent_shot.write_bytes(b"PNG_RECENT" * 500)
    old_shot = desktop / "Screenshot 2026-08-10 at 09.12.00.png"
    old_shot.write_bytes(b"PNG_OLD" * 500)
    old_ts = time.time() - 60 * 86400
    os.utime(old_shot, (old_ts, old_ts))
    (downloads / "dzfp_20260915_taxi_invoice.ofd").write_bytes(b"OFD_SAMPLE" * 200)

    # 9. Protected App Data directory (simulating active tool DB)
    db_dir = docs / "Databases"
    db_dir.mkdir(parents=True, exist_ok=True)
    (db_dir / "default.db").write_bytes(b"SQLITE_SIMULATED_APP_DB" * 50)

    # 10. Git repo with unpushed commit, .env.local placeholder, AND untracked Pitch PPT!
    repo = desktop / "project-nova-web"
    repo.mkdir(parents=True, exist_ok=True)
    (repo / "README.md").write_text("# Project Nova\nDemo web app.\n", encoding="utf-8")
    (repo / ".gitignore").write_text(".env.local\n*.pptx\n", encoding="utf-8")
    (repo / ".env.local").write_text("DEMO_API_KEY=placeholder_value_not_real\nDEMO_ENDPOINT=https://example.com\n", encoding="utf-8")
    make_minimal_pptx(repo / "ProjectNova_Final_Pitch_Deck.pptx", "Project Nova 决赛路演终稿 BP")
    try:
        subprocess.run(["git", "-C", str(repo), "init", "-q"], check=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.name", "Demo User"], check=True)
        subprocess.run(["git", "-C", str(repo), "config", "user.email", "demo@example.com"], check=True)
        subprocess.run(["git", "-C", str(repo), "add", "README.md", ".gitignore"], check=True)
        subprocess.run(["git", "-C", str(repo), "commit", "-q", "-m", "feat: initial demo commit"], check=True)
    except Exception:
        pass

    # 11. Sample apply plan for 1-click verification
    sample_plan = {
        "staging_dir": str(downloads / "Pending_Delete_Demo"),
        "actions": [
            {"op": "stage_delete", "src": str(downloads / "SampleEditor-2.1.0-arm64.dmg")},
            {"op": "stage_delete", "src": str(downloads / "SampleEditor-2.1.0-arm64 (1).dmg")},
            {"op": "stage_delete", "src": str(downloads / "Campaign_Banner_copy.png")},
            {"op": "stage_delete", "src": str(review_dir)},
            {"op": "stage_delete", "src": str(desktop / "Work_Drafts" / "~$Architecture_Spec.docx")},
            {"op": "stage_delete", "src": str(desktop / "Work_Drafts" / "app.js.bak3")},
            {"op": "move", "src": str(desktop / "index.html"), "dst_dir": str(docs / "2026_CompanyA/01_产品官网"), "new_name": "ProjectNova_index.html"},
            {"op": "move", "src": str(downloads / "演示文稿1.pptx"), "dst_dir": str(docs / "2026_CompanyA/01_产品官网")},
            {"op": "move", "src": str(desktop / "Campaign_Banner.png"), "dst_dir": str(docs / "2026_CompanyA/02_设计成图")},
            {"op": "move", "src": str(desktop / "Product_Plan_v2.0.md"), "dst_dir": str(docs / "2026_CompanyA/01_产品官网")},
            {"op": "move", "src": str(desktop / "Product_Plan_v1.0.md"), "dst_dir": str(docs / "2026_CompanyA/01_产品官网/旧版存档")},
            {"op": "cleanup_empty", "src": str(desktop / "Work_Drafts")},
        ],
    }
    (root / "sample_plan.json").write_text(json.dumps(sample_plan, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✅ 脱敏演示沙盒已生成：{root}")
    print(f"   下一步可运行：python3 scripts/audit_scan.py {root} --format markdown")


def main() -> None:
    parser = argparse.ArgumentParser(description="生成 SafeFileTidy 脱敏演练沙盒")
    parser.add_argument("output_dir", nargs="?", default="/tmp/safe-file-tidy-demo", help="沙盒输出路径")
    args = parser.parse_args()
    create_demo(Path(args.output_dir).expanduser())


if __name__ == "__main__":
    main()
