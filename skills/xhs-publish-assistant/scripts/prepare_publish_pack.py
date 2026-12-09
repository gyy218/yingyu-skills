#!/usr/bin/env python3
"""
xhs-publish-assistant: Zero-dependency validator & publish-pack builder.

Validates local Xiaohongshu publish inputs (video/images, cover, title <= 20 chars,
clean prose <= 1000 chars, tags, location, scheduled time 2h-14d) and generates:
  1. publish-manifest.json  (clean structured payload for browser form filling)
  2. publish-ready.html     (one-click copy dashboard fallback)
"""

import argparse
import datetime as dt
import html
import json
import os
import re
import sys
from pathlib import Path

VIDEO_EXTS = {".mp4", ".mov", ".m4v", ".mkv", ".avi", ".webm"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".heic"}
MAX_TITLE_LEN = 20
MAX_BODY_LEN = 1000
MAX_IMAGES = 18


def strip_markdown(text: str) -> str:
    """Remove common Markdown formatting so copy looks native on Xiaohongshu."""
    if not text:
        return ""
    cleaned = text.replace("\r\n", "\n")
    # Remove fenced code blocks markers while preserving inner lines
    cleaned = re.sub(r"```[a-zA-Z0-9_-]*\n?", "", cleaned)
    # Convert markdown links [label](url) -> label
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cleaned)
    # Remove bold/italic/inline-code wrappers
    cleaned = re.sub(r"\*\*([^*]+)\*\*", r"\1", cleaned)
    cleaned = re.sub(r"__([^_]+)__", r"\1", cleaned)
    cleaned = re.sub(r"`([^`]+)`", r"\1", cleaned)
    # Remove leading ATX headings (#, ##, ###)
    cleaned = re.sub(r"(?m)^[ \t]{0,3}#{1,6}[ \t]+", "", cleaned)
    # Remove blockquote prefix
    cleaned = re.sub(r"(?m)^[ \t]*>[ \t]?", "", cleaned)
    # Convert bare '- ' list bullets to clean dot '· '
    cleaned = re.sub(r"(?m)^[ \t]*[-*][ \t]+", "· ", cleaned)
    # Collapse 3+ blank lines to 2
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def normalize_tags(raw_tags) -> list[str]:
    if not raw_tags:
        return []
    if isinstance(raw_tags, str):
        parts = re.split(r"[\s,，]+", raw_tags.strip())
    else:
        parts = [str(t).strip() for t in raw_tags]
    seen = set()
    result = []
    for t in parts:
        t = t.lstrip("#").strip()
        if not t:
            continue
        key = t.lower()
        if key not in seen:
            seen.add(key)
            result.append(t)
    return result


def validate_schedule(schedule_str: str) -> tuple[bool, str]:
    if not schedule_str:
        return True, ""
    try:
        target = dt.datetime.strptime(schedule_str.strip(), "%Y-%m-%d %H:%M")
    except ValueError:
        return False, "定时时间格式需为 YYYY-MM-DD HH:MM（例如 2026-12-03 18:00）"

    now = dt.datetime.now()
    min_dt = now + dt.timedelta(hours=2)
    max_dt = now + dt.timedelta(days=14)
    if target < min_dt:
        return False, f"定时时间需至少晚于当前时间 2 小时（当前最早可设：{min_dt.strftime('%Y-%m-%d %H:%M')}）"
    if target > max_dt:
        return False, f"定时时间需在未来 14 天以内（最晚可设：{max_dt.strftime('%Y-%m-%d %H:%M')}）"
    return True, ""


def build_html_dashboard(manifest: dict, warnings: list[str], errors: list[str]) -> str:
    def esc(val: str) -> str:
        return html.escape(val or "")

    tags_str = " ".join(f"#{t}" for t in manifest.get("tags", []))
    full_body = manifest.get("body", "")
    body_with_tags = f"{full_body}\n\n{tags_str}".strip() if full_body and tags_str else (full_body or tags_str)

    media_rows = []
    for idx, m in enumerate(manifest.get("media_files", []), start=1):
        status = "✓ 存在" if m["exists"] else "✕ 未找到"
        badge_cls = "ok" if m["exists"] else "err"
        media_rows.append(
            f'<div class="file-row"><span class="idx">#{idx}</span>'
            f'<span class="fpath">{esc(m["path"])}</span>'
            f'<span class="badge {badge_cls}">{status}</span></div>'
        )
    if manifest.get("cover_file"):
        c = manifest["cover_file"]
        status = "✓ 存在" if c["exists"] else "✕ 未找到"
        badge_cls = "ok" if c["exists"] else "err"
        media_rows.append(
            f'<div class="file-row"><span class="idx">封面</span>'
            f'<span class="fpath">{esc(c["path"])}</span>'
            f'<span class="badge {badge_cls}">{status}</span></div>'
        )
    media_html = "\n".join(media_rows) or '<div class="empty">未指定本地素材路径（请手动拖入小红书后台）</div>'

    alert_items = [f'<li class="err">错误：{esc(e)}</li>' for e in errors] + [
        f'<li class="warn">提示：{esc(w)}</li>' for w in warnings
    ]
    alerts_html = (
        f'<div class="alerts"><strong>发布前核对提示</strong><ul>{"".join(alert_items)}</ul></div>'
        if alert_items
        else '<div class="alerts ok-box">✓ 全部合规项校验通过，可直接填入小红书创作后台！</div>'
    )

    mode_label = "视频笔记" if manifest["mode"] == "video" else "图文笔记"
    schedule_label = manifest.get("schedule_time") or "立即发布 / 存草稿"

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>小红书一键发布准备看板</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    font-family: "PingFang SC", -apple-system, BlinkMacSystemFont, sans-serif;
    background: #F6F5FB;
    color: #1D1830;
    padding: 28px 20px 60px;
  }}
  .wrap {{ max-width: 860px; margin: 0 auto; display: flex; flex-direction: column; gap: 16px; }}
  .hero {{
    background: #FFFFFF;
    border: 1px solid #E5E0F5;
    border-radius: 20px;
    padding: 22px 24px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 16px;
  }}
  .hero h1 {{ font-size: 22px; font-weight: 800; }}
  .meta {{ font-size: 13px; color: #635B7D; margin-top: 6px; }}
  .btn-primary {{
    background: #FF2442;
    color: #FFF;
    text-decoration: none;
    font-weight: 700;
    font-size: 13.5px;
    padding: 10px 18px;
    border-radius: 999px;
    white-space: nowrap;
  }}
  .alerts {{
    background: #FFFBEB;
    border: 1px solid #FDE68A;
    border-radius: 14px;
    padding: 14px 18px;
    font-size: 13px;
    line-height: 1.6;
  }}
  .alerts.ok-box {{ background: #ECFDF5; border-color: #A7F3D0; color: #065F46; font-weight: 700; }}
  .alerts ul {{ margin: 6px 0 0 18px; }}
  .alerts li.err {{ color: #B91C1C; font-weight: 700; }}
  .alerts li.warn {{ color: #92400E; }}
  .card {{
    background: #FFFFFF;
    border: 1px solid #E5E0F5;
    border-radius: 16px;
    padding: 18px 20px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }}
  .card-head {{ display: flex; justify-content: space-between; align-items: center; gap: 12px; }}
  .card-title {{ font-size: 14.5px; font-weight: 800; color: #2B214A; }}
  .copy-btn {{
    border: 1px solid #D8CEF5;
    background: #F5F2FF;
    color: #5B21B6;
    font-size: 12.5px;
    font-weight: 700;
    padding: 5px 12px;
    border-radius: 999px;
    cursor: pointer;
  }}
  .copy-btn.done {{ background: #10B981; color: #FFF; border-color: #10B981; }}
  pre.field {{
    font-family: inherit;
    white-space: pre-wrap;
    word-break: break-word;
    background: #FAF9FF;
    border: 1px solid #ECE8F8;
    border-radius: 12px;
    padding: 12px 14px;
    font-size: 14px;
    line-height: 1.65;
  }}
  .grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }}
  .file-row {{
    display: flex;
    align-items: center;
    gap: 10px;
    background: #FAF9FF;
    border: 1px solid #ECE8F8;
    border-radius: 10px;
    padding: 8px 12px;
    font-size: 12.5px;
  }}
  .idx {{ font-weight: 800; color: #6D28D9; min-width: 34px; }}
  .fpath {{ flex: 1; font-family: "SF Mono", Menlo, monospace; overflow-wrap: anywhere; }}
  .badge {{ font-size: 11.5px; font-weight: 700; padding: 2px 8px; border-radius: 999px; white-space: nowrap; }}
  .badge.ok {{ background: #DCFCE7; color: #166534; }}
  .badge.err {{ background: #FEE2E2; color: #991B1B; }}
  .empty {{ font-size: 13px; color: #7C7399; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="hero">
    <div>
      <h1>小红书一键发布准备看板</h1>
      <div class="meta">类型：{mode_label} · 赛道：{esc(manifest.get("niche", "通用"))} · 计划时间：{esc(schedule_label)}</div>
    </div>
    <a class="btn-primary" href="https://creator.xiaohongshu.com/publish/publish" target="_blank" rel="noopener">打开小红书创作后台 →</a>
  </div>

  {alerts_html}

  <div class="card">
    <div class="card-head">
      <div class="card-title">1. 素材文件清单（先拖入后台等待 100% 上传）</div>
    </div>
    {media_html}
  </div>

  <div class="card">
    <div class="card-head">
      <div class="card-title">2. 标题（{len(manifest.get("title", ""))} / {MAX_TITLE_LEN} 字）</div>
      <button class="copy-btn" onclick="copyText('f-title', this)">一键复制标题</button>
    </div>
    <pre class="field" id="f-title">{esc(manifest.get("title", ""))}</pre>
  </div>

  <div class="card">
    <div class="card-head">
      <div class="card-title">3. 干净正文（不含标签 · {len(full_body)} / {MAX_BODY_LEN} 字）</div>
      <div style="display:flex;gap:8px;">
        <button class="copy-btn" onclick="copyText('f-body', this)">复制纯正文</button>
        <button class="copy-btn" onclick="copyText('f-body-tags', this)">复制正文+标签</button>
      </div>
    </div>
    <pre class="field" id="f-body">{esc(full_body)}</pre>
    <pre class="field" id="f-body-tags" style="display:none;">{esc(body_with_tags)}</pre>
  </div>

  <div class="card">
    <div class="card-head">
      <div class="card-title">4. 话题标签（建议在后台逐个键入 # 并点选蓝色下拉项）</div>
      <button class="copy-btn" onclick="copyText('f-tags', this)">复制全部标签</button>
    </div>
    <pre class="field" id="f-tags">{esc(tags_str)}</pre>
  </div>

  <div class="grid-2">
    <div class="card">
      <div class="card-head">
        <div class="card-title">5. 地点 POI（探店/同城）</div>
        <button class="copy-btn" onclick="copyText('f-loc', this)">复制地点</button>
      </div>
      <pre class="field" id="f-loc">{esc(manifest.get("location", "") or "（无需填写）")}</pre>
    </div>

    <div class="card">
      <div class="card-head">
        <div class="card-title">6. 定时发布时间</div>
        <button class="copy-btn" onclick="copyText('f-time', this)">复制时间</button>
      </div>
      <pre class="field" id="f-time">{esc(schedule_label)}</pre>
    </div>
  </div>

  <div class="card">
    <div class="card-head">
      <div class="card-title">7. 发布后置顶首评（可选）</div>
      <button class="copy-btn" onclick="copyText('f-pin', this)">复制首评</button>
    </div>
    <pre class="field" id="f-pin">{esc(manifest.get("pinned_comment", "") or "（未设置）")}</pre>
  </div>
</div>

<script>
function copyText(id, btn) {{
  const text = document.getElementById(id).innerText;
  navigator.clipboard.writeText(text).then(() => {{
    const old = btn.innerText;
    btn.innerText = '已复制 ✓';
    btn.classList.add('done');
    setTimeout(() => {{ btn.innerText = old; btn.classList.remove('done'); }}, 1500);
  }});
}}
</script>
</body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate and build a Xiaohongshu publish pack.")
    parser.add_argument("--input", required=True, help="Path to raw JSON publish input file")
    parser.add_argument("--out-dir", required=True, help="Output directory for manifest and HTML dashboard")
    args = parser.parse_args()

    input_path = Path(args.input).expanduser().resolve()
    if not input_path.is_file():
        print(f"ERROR: Input JSON not found: {input_path}", file=sys.stderr)
        return 1

    with input_path.open("r", encoding="utf-8") as f:
        raw = json.load(f)

    errors: list[str] = []
    warnings: list[str] = []

    mode = str(raw.get("mode", "video")).strip().lower()
    if mode not in {"video", "image"}:
        errors.append(f"不支持的发布类型 mode='{mode}'，请填写 'video' 或 'image'")

    title = strip_markdown(str(raw.get("title", ""))).replace("\n", " ").strip()
    if not title:
        errors.append("标题不能为空")
    elif len(title) > MAX_TITLE_LEN:
        errors.append(f"标题当前 {len(title)} 字，超出小红书 {MAX_TITLE_LEN} 字上限，请精简后再填表")

    body = strip_markdown(str(raw.get("body", "")))
    if len(body) > MAX_BODY_LEN:
        errors.append(f"正文当前 {len(body)} 字，超出小红书 {MAX_BODY_LEN} 字上限")

    tags = normalize_tags(raw.get("tags", []))
    if not tags:
        warnings.append("未设置话题标签，建议补充 5–10 个精准标签以获取搜索流量")
    elif len(tags) > 10:
        warnings.append(f"当前共 {len(tags)} 个标签，建议精简到 5–10 个以防人群泛化")

    media_paths = raw.get("media_paths", [])
    if isinstance(media_paths, str):
        media_paths = [media_paths]
    media_files = []
    for p in media_paths:
        if not str(p).strip():
            continue
        fp = Path(str(p)).expanduser()
        exists = fp.is_file()
        ext = fp.suffix.lower()
        media_files.append({"path": str(fp), "exists": exists, "ext": ext})
        if not exists:
            errors.append(f"素材文件不存在：{fp}")
        elif mode == "video" and ext not in VIDEO_EXTS:
            warnings.append(f"视频模式文件扩展名非常规：{fp.name}")
        elif mode == "image" and ext not in IMAGE_EXTS:
            warnings.append(f"图文模式文件扩展名非常规：{fp.name}")

    if mode == "video" and len(media_files) > 1:
        warnings.append("视频笔记仅支持上传 1 个视频文件，请确认只保留主视频")
    if mode == "image" and len(media_files) > MAX_IMAGES:
        errors.append(f"图文笔记最多支持 {MAX_IMAGES} 张图片，当前提供了 {len(media_files)} 张")

    cover_file = None
    cover_raw = str(raw.get("cover_path", "") or "").strip()
    if cover_raw:
        cp = Path(cover_raw).expanduser()
        cover_file = {"path": str(cp), "exists": cp.is_file(), "ext": cp.suffix.lower()}
        if not cover_file["exists"]:
            errors.append(f"封面文件不存在：{cp}")

    schedule_time = str(raw.get("schedule_time", "") or "").strip()
    sched_ok, sched_msg = validate_schedule(schedule_time)
    if not sched_ok:
        errors.append(sched_msg)

    niche = str(raw.get("niche", "通用") or "通用").strip()
    location = str(raw.get("location", "") or "").strip()
    if "美食" in niche or "探店" in niche:
        if not location:
            warnings.append("美食探店类笔记强烈建议填写地点 POI（店名+商圈），更容易吃到同城搜索流量")

    manifest = {
        "mode": mode,
        "niche": niche,
        "title": title,
        "title_length": len(title),
        "body": body,
        "body_length": len(body),
        "tags": tags,
        "location": location,
        "schedule_time": schedule_time,
        "pinned_comment": strip_markdown(str(raw.get("pinned_comment", "") or "")),
        "media_files": media_files,
        "cover_file": cover_file,
        "validation": {
            "passed": len(errors) == 0,
            "errors": errors,
            "warnings": warnings,
        },
    }

    out_dir = Path(args.out_dir).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest_path = out_dir / "publish-manifest.json"
    html_path = out_dir / "publish-ready.html"

    with manifest_path.open("w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    dashboard_html = build_html_dashboard(manifest, warnings, errors)
    with html_path.open("w", encoding="utf-8") as f:
        f.write(dashboard_html)

    print(json.dumps({
        "manifest": str(manifest_path),
        "dashboard": str(html_path),
        "passed": len(errors) == 0,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "errors": errors,
        "warnings": warnings,
    }, ensure_ascii=False, indent=2))
    return 0 if len(errors) == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
