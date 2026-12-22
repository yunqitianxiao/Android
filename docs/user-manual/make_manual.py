#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""两遍构建：先出带空页码的目录版 PDF，回读每章所在页，再重建成带页码的最终稿。"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import build_manual


def headings(md_text):
    """取正文标题（跳过封面三行 # / ## / ###）。"""
    out, seen = [], 0
    for ln in md_text.split("\n"):
        m = re.match(r"^(#{1,3})\s+(\S.*)$", ln.strip())
        if not m:
            continue
        level = len(m.group(1))
        if level <= 3 and seen < 3:
            seen += 1  # 封面标题块
            continue
        out.append((level, m.group(2).strip()))
    return out


def to_pdf(docx: Path):
    subprocess.run(
        ["soffice", "--headless", "--convert-to", "pdf", docx.name, "--outdir", "."],
        cwd=docx.parent, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    return docx.with_suffix(".pdf")


def page_of_heading(pdf: Path, text: str, start: int = 1) -> int:
    needle = re.sub(r"\s+", "", text)
    info = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True).stdout
    total = int(re.search(r"Pages:\s+(\d+)", info).group(1))
    for page in range(start, total + 1):
        txt = subprocess.run(
            ["pdftotext", "-f", str(page), "-l", str(page), str(pdf), "-"],
            capture_output=True, text=True,
        ).stdout
        if needle in re.sub(r"\s+", "", txt):
            return page
    return 0


def last_toc_page(pdf: Path) -> int:
    info = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True).stdout
    total = int(re.search(r"Pages:\s+(\d+)", info).group(1))
    last = 0
    for page in range(1, min(total, 6) + 1):
        txt = subprocess.run(
            ["pdftotext", "-f", str(page), "-l", str(page), str(pdf), "-"],
            capture_output=True, text=True,
        ).stdout
        if "目录" in re.sub(r"\s+", "", txt) and ("....." in txt or "…" in txt):
            last = page
    return last


def main(src, dst):
    md = Path(src).read_text(encoding="utf-8")
    heads = headings(md)
    dst = Path(dst)

    with tempfile.TemporaryDirectory(dir=dst.parent) as tmp:
        draft = Path(tmp) / "draft.docx"
        build_manual.build(md, str(draft), toc=[(lv, t, "") for lv, t in heads])
        pdf = to_pdf(draft)
        pages = []
        # 目录本身也含各级标题，从目录页之后开始找，否则全部命中目录页
        cursor = last_toc_page(pdf) + 1
        for lv, t in heads:
            pg = page_of_heading(pdf, t, cursor)
            cursor = pg or cursor
            pages.append((lv, t, pg or ""))

    build_manual.build(md, str(dst), toc=pages)
    final_pdf = to_pdf(dst)
    print(f"OK -> {dst} / {final_pdf}")
    for lv, t, pg in pages:
        print(f"  {'  ' * (lv - 2)}{t} ... {pg}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
