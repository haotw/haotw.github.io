#!/usr/bin/env python3
"""把已有的 Markdown 笔记导入 Hexo 博客：自动补 front-matter、搬运图片并改写路径。

默认「试运行」，只打印将要做什么；加 --apply 才真正写入。

规则：
  1. 已有 YAML front-matter 的笔记：原样保留，只补齐缺失的 categories / tags；
  2. 没有 front-matter 的：标题取 front-matter / 正文一级标题 / 文件名，
     日期取文件修改时间；
  3. 正文里引用的本地图片（相对路径）复制到
     source/images/notes/<文章名>/ 并改写为 /images/notes/<文章名>/xxx.png；
  4. 目标文件名取标题，自动去掉 Windows 非法字符。

用法：
    python scripts/import_note.py 笔记.md --category 学习笔记
    python scripts/import_note.py D:\\notes --category 学习笔记 --tags "Python,Agent" --apply
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

SITE_ROOT = Path(__file__).resolve().parent.parent
POSTS_DIR = SITE_ROOT / "source" / "_posts"
IMAGES_ROOT = SITE_ROOT / "source" / "images" / "notes"

FRONT_MATTER_RE = re.compile(r"^---\r?\n(.*?)\r?\n---\r?\n?", re.S)
IMAGE_RE = re.compile(r"!\[([^\]]*)\]\((?!https?://|data:|/)([^)\s]+)\)")
INVALID_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe_name(name: str) -> str:
    """去掉 Windows 文件名非法字符。"""
    cleaned = INVALID_CHARS.sub("-", name).strip().rstrip(".")
    return cleaned or "untitled"


def split_front_matter(text: str) -> tuple[bool, str, str]:
    """拆出 (是否有 front-matter, front-matter 内容, 正文)。"""
    m = FRONT_MATTER_RE.match(text)
    if m:
        return True, m.group(1), text[m.end() :]
    return False, "", text


def title_from_body(body: str, fallback: str) -> str:
    m = re.search(r"^#\s+(.+?)\s*$", body, re.M)
    return m.group(1).strip() if m else fallback


def import_one(path: Path, category: str, tags: list[str], apply: bool) -> dict:
    raw = path.read_text(encoding="utf-8-sig")
    has_fm, fm, body = split_front_matter(raw)

    # ── 标题 ──
    title = title_from_body(body, path.stem)
    if has_fm:
        m = re.search(r"^title:\s*(.+?)\s*$", fm, re.M)
        if m:
            title = m.group(1).strip().strip("\"'")

    date_str = datetime.fromtimestamp(path.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")

    # ── front-matter 补齐 ──
    if has_fm:
        new_fm = fm
        if not re.search(r"^title:", new_fm, re.M):
            new_fm = f"title: {title}\n{new_fm}"
        if not re.search(r"^categories:", new_fm, re.M):
            new_fm += f"\ncategories:\n  - {category}"
        if tags and not re.search(r"^tags:", new_fm, re.M):
            new_fm += "\ntags:\n" + "\n".join(f"  - {t}" for t in tags)
    else:
        new_fm = f"title: {title}\ndate: {date_str}\ncategories:\n  - {category}"
        if tags:
            new_fm += "\ntags:\n" + "\n".join(f"  - {t}" for t in tags)

    # ── 图片搬运 ──
    slug = safe_name(title)
    image_dir = IMAGES_ROOT / slug
    copied: list[str] = []
    missing: list[str] = []

    def repl(m: re.Match) -> str:
        alt, rel = m.group(1), m.group(2).strip("<>")
        src = (path.parent / rel).resolve()
        if not src.is_file():
            missing.append(rel)
            return m.group(0)
        dest_name = safe_name(src.name)
        copied.append(dest_name)
        if apply:
            image_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, image_dir / dest_name)
        return f"![{alt}](/images/notes/{slug}/{dest_name})"

    new_body = IMAGE_RE.sub(repl, body)

    out_path = POSTS_DIR / f"{slug}.md"
    content = f"---\n{new_fm}\n---\n\n{new_body.lstrip()}"
    if apply:
        POSTS_DIR.mkdir(parents=True, exist_ok=True)
        out_path.write_text(content, encoding="utf-8")

    return {
        "source": path.name,
        "title": title,
        "target": out_path.relative_to(SITE_ROOT),
        "images": copied,
        "missing": missing,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="导入 Markdown 笔记到 Hexo")
    ap.add_argument("source", help="单个 .md 文件或包含 .md 的目录")
    ap.add_argument("--category", default="学习笔记", help="默认分类")
    ap.add_argument("--tags", default="", help="逗号分隔的标签")
    ap.add_argument("--apply", action="store_true", help="真正写入（默认只试运行）")
    args = ap.parse_args(argv)

    src = Path(args.source).expanduser()
    if src.is_dir():
        files = sorted(p for p in src.glob("*.md") if p.is_file())
    elif src.is_file():
        files = [src]
    else:
        print(f"找不到路径: {src}", file=sys.stderr)
        return 1

    if not files:
        print("没有找到 .md 文件。")
        return 0

    tags = [t.strip() for t in args.tags.split(",") if t.strip()]
    mode = "【写入】" if args.apply else "【试运行，加 --apply 才会真正写入】"
    print(f"站点根目录: {SITE_ROOT}")
    print(f"模式: {mode}\n")

    total_images = 0
    for f in files:
        r = import_one(f, args.category, tags, args.apply)
        total_images += len(r["images"])
        print(f"  {r['source']}")
        print(f"    标题: {r['title']}")
        print(f"    目标: {r['target']}")
        if r["images"]:
            suffix = "（已复制）" if args.apply else "（试运行，未复制）"
            print(f"    图片: {len(r['images'])} 张 {suffix}")
        for miss in r["missing"]:
            print(f"    ! 图片不存在，保持原样: {miss}")

    print()
    if args.apply:
        print(f"完成：{len(files)} 篇，图片 {total_images} 张。")
        print("下一步：npx hexo clean; npx hexo generate; npx hexo server")
    else:
        print("这只是试运行，没有写入任何文件。确认无误后加 --apply 重跑。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
