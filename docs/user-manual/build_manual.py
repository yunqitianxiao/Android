#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把本方案 Markdown 转成排版贴近模板的 .docx（标题页 + 分级标题 + 网格表格 + 页脚）。

用法: python3 md2docx.py <input.md> <output.docx>
"""
import re
import sys

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import (
    WD_ALIGN_PARAGRAPH,
    WD_BREAK,
    WD_TAB_ALIGNMENT,
    WD_TAB_LEADER,
)
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BODY_CN = "宋体"
BODY_EN = "Times New Roman"
HEAD_CN = "黑体"
HEAD_EN = "Arial"
MONO_CN = "宋体"
MONO_EN = "Consolas"

ACCENT = RGBColor(0x1F, 0x3B, 0x73)  # 深蓝，用于标题
GREY = RGBColor(0x59, 0x59, 0x59)


# ---------------------------------------------------------------- 低层工具

def set_run_font(run, cn=BODY_CN, en=BODY_EN, size=None, bold=None, color=None):
    run.font.name = en
    run._element.rPr.rFonts.set(qn("w:eastAsia"), cn)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if color is not None:
        run.font.color.rgb = color


def shade(cell_or_para, hex_fill):
    """给单元格或段落加背景底色。"""
    el = cell_or_para._element
    pr = el.get_or_add_tcPr() if el.tag.endswith("tc") else el.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    pr.append(shd)


def para_border_left(para, hex_color="1F3B73", size=18):
    """给段落加左侧竖线（用于引用块）。"""
    pPr = para._element.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    left = OxmlElement("w:left")
    left.set(qn("w:val"), "single")
    left.set(qn("w:sz"), str(size))
    left.set(qn("w:space"), "8")
    left.set(qn("w:color"), hex_color)
    borders.append(left)
    pPr.append(borders)


def set_repeat_header(row):
    """表格首行跨页重复。"""
    trPr = row._element.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    trPr.append(el)


INLINE_RE = re.compile(r"(\*\*.+?\*\*|`[^`]+`)")


def add_inline(para, text, size=10.5, base_bold=False, cn=BODY_CN, en=BODY_EN):
    """写入一段含 **加粗** / `代码` 的文本。"""
    text = text.replace("\\|", "|")
    for chunk in INLINE_RE.split(text):
        if not chunk:
            continue
        if chunk.startswith("**") and chunk.endswith("**") and len(chunk) > 4:
            r = para.add_run(chunk[2:-2])
            set_run_font(r, cn, en, size, bold=True)
        elif chunk.startswith("`") and chunk.endswith("`") and len(chunk) > 2:
            r = para.add_run(chunk[1:-1])
            set_run_font(r, MONO_CN, MONO_EN, size - 0.5, bold=base_bold)
        else:
            r = para.add_run(chunk)
            set_run_font(r, cn, en, size, bold=base_bold)


def blank(doc, size=6):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(size)
    p.paragraph_format.space_before = Pt(0)
    return p


# ---------------------------------------------------------------- 块级渲染

def add_heading(doc, level, text):
    sizes = {1: 15, 2: 13, 3: 11.5}
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(13 if level == 1 else 9)
    pf.space_after = Pt(6 if level == 1 else 4)
    pf.keep_with_next = True
    r = p.add_run(text)
    set_run_font(r, HEAD_CN, HEAD_EN, sizes.get(level, 11), bold=True, color=ACCENT)
    return p


def add_bullet(doc, text, level=0):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Cm(0.75 + 0.6 * level)
    pf.first_line_indent = Cm(-0.45)
    pf.space_after = Pt(2)
    pf.line_spacing = 1.25
    mark = "●" if level == 0 else "○"
    r = p.add_run(mark + "  ")
    set_run_font(r, BODY_CN, BODY_EN, 8, color=ACCENT)
    add_inline(p, text)
    return p


def add_body(doc, text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_after = Pt(4)
    pf.line_spacing = 1.32
    add_inline(p, text)
    return p


def add_quote(doc, text):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Cm(0.5)
    pf.space_before = Pt(4)
    pf.space_after = Pt(6)
    pf.line_spacing = 1.35
    para_border_left(p)
    add_inline(p, text, size=9.8)
    return p


def add_code(doc, lines):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Cm(0.5)
    pf.space_before = Pt(4)
    pf.space_after = Pt(6)
    pf.line_spacing = 1.0
    shade(p, "F4F6F8")
    for i, ln in enumerate(lines):
        r = p.add_run(ln)
        set_run_font(r, MONO_CN, MONO_EN, 8.5)
        if i != len(lines) - 1:
            r.add_break()
    return p


def add_table(doc, rows):
    ncol = max(len(r) for r in rows)
    t = doc.add_table(rows=0, cols=ncol)
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = True
    for ri, row in enumerate(rows):
        trow = t.add_row()
        # 禁止单行跨页断开（否则续页首行会出现半截行、前几列空白）
        trPr = trow._element.get_or_add_trPr()
        cant = OxmlElement("w:cantSplit")
        trPr.append(cant)
        cells = trow.cells
        for ci in range(ncol):
            txt = row[ci] if ci < len(row) else ""
            cell = cells[ci]
            cell.text = ""
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(1)
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.line_spacing = 1.15
            if ri == 0:
                add_inline(p, txt, size=9, base_bold=True, cn=HEAD_CN, en=HEAD_EN)
                shade(cell, "E8EDF5")
            else:
                add_inline(p, txt, size=9)
    if t.rows:
        set_repeat_header(t.rows[0])
    blank(doc, 5)
    return t


def add_toc(doc, entries, title="目 录"):
    """目录页：右对齐制表位 + 点线引导，entries = [(level, text, page), ...]。"""
    h = doc.add_paragraph()
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    h.paragraph_format.space_before = Pt(6)
    h.paragraph_format.space_after = Pt(14)
    r = h.add_run(title)
    set_run_font(r, HEAD_CN, HEAD_EN, 18, bold=True, color=ACCENT)
    for level, text, page in entries:
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.left_indent = Cm(0 if level <= 2 else 0.8)
        pf.space_after = Pt(4)
        pf.line_spacing = 1.3
        pf.tab_stops.add_tab_stop(
            Cm(16.4), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS
        )
        size = 10.5 if level <= 2 else 10
        r = p.add_run(text)
        set_run_font(r, HEAD_CN if level <= 2 else BODY_CN, HEAD_EN, size, bold=level <= 2)
        r.add_tab()
        r2 = p.add_run(str(page))
        set_run_font(r2, BODY_CN, BODY_EN, size)
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


# ---------------------------------------------------------------- 主流程

def build(md_text, out_path, toc=None):
    lines = md_text.split("\n")
    doc = Document()

    # 页面设置：A4 + 页边距
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.top_margin = sec.bottom_margin = Cm(2.2)
    sec.left_margin = sec.right_margin = Cm(2.2)

    # 正文默认样式
    st = doc.styles["Normal"]
    st.font.name = BODY_EN
    st.font.size = Pt(10.5)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), BODY_CN)

    # 页脚
    footer = sec.footer
    fp = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    # 页脚文字从 md 现取（H1 = 文档名，首个 ### = 版本行），避免换项目时残留上一个项目的页脚
    h1 = next((m.group(1).strip() for m in
               (re.match(r"^#\s+(.+?)\s*$", ln) for ln in lines) if m), "")
    ver = next((m.group(1).strip() for m in
                (re.match(r"^###\s+(.+?)\s*$", ln) for ln in lines) if m), "")
    studio = next((m.group(1).strip() for m in
                   (re.match(r"^\|\s*编制单位\s*\|\s*(.+?)\s*\|\s*$", ln) for ln in lines) if m), "")
    fr = fp.add_run(" · ".join(p for p in (h1, ver, studio) if p))
    set_run_font(fr, BODY_CN, BODY_EN, 8, color=GREY)

    i = 0
    n = len(lines)
    title_done = False
    pending_table = []
    cover_done = False

    def flush_table():
        nonlocal pending_table, cover_done
        if pending_table:
            add_table(doc, pending_table)
            pending_table = []
            # 封面信息表之后分页，正文从新一页开始
            if title_done and not cover_done:
                cover_done = True
                doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
                if toc:
                    add_toc(doc, toc)

    while i < n:
        raw = lines[i]
        line = raw.rstrip()
        stripped = line.strip()

        # --- 表格累积 ---
        if stripped.startswith("|") and stripped.endswith("|"):
            cells = [c.strip() for c in stripped[1:-1].split("|")]
            if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                pending_table.append(cells)
            i += 1
            continue
        else:
            flush_table()

        # --- 代码块 ---
        if stripped.startswith("```"):
            i += 1
            buf = []
            while i < n and not lines[i].strip().startswith("```"):
                buf.append(lines[i].rstrip())
                i += 1
            i += 1
            add_code(doc, buf)
            continue

        # --- 空行 ---
        if not stripped:
            i += 1
            continue

        # --- 分隔线 ---
        if re.fullmatch(r"-{3,}", stripped):
            if title_done:
                blank(doc, 4)
            i += 1
            continue

        # --- 标题 ---
        m = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if m:
            level, text = len(m.group(1)), m.group(2).strip()
            if not title_done:
                # 封面标题块
                if level == 1:
                    p = doc.add_paragraph()
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    p.paragraph_format.space_before = Pt(40)
                    p.paragraph_format.space_after = Pt(6)
                    r = p.add_run(text)
                    set_run_font(r, HEAD_CN, HEAD_EN, 24, bold=True, color=ACCENT)
                elif level == 2:
                    p = doc.add_paragraph()
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    p.paragraph_format.space_after = Pt(4)
                    r = p.add_run(text)
                    set_run_font(r, HEAD_CN, HEAD_EN, 13, bold=False, color=GREY)
                else:
                    p = doc.add_paragraph()
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    p.paragraph_format.space_after = Pt(18)
                    r = p.add_run(text)
                    set_run_font(r, HEAD_CN, HEAD_EN, 14, bold=True)
                    title_done = True
                i += 1
                continue
            add_heading(doc, level, text)
            i += 1
            continue

        # --- 引用 ---
        if stripped.startswith(">"):
            add_quote(doc, stripped.lstrip("> ").strip())
            i += 1
            continue

        # --- 列表 ---
        m = re.match(r"^(\s*)[-*]\s+(.*)$", line)
        if m:
            indent = len(m.group(1))
            add_bullet(doc, m.group(2).strip(), level=1 if indent >= 2 else 0)
            i += 1
            continue
        m = re.match(r"^(\s*)\d+\.\s+(.*)$", line)
        if m:
            add_bullet(doc, m.group(2).strip(), level=1 if len(m.group(1)) >= 2 else 0)
            i += 1
            continue

        # --- 图片 ---
        m = re.fullmatch(r"!\[(.*?)\]\((.+?)\)", stripped)
        if m:
            alt, src = m.group(1), m.group(2)
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(6)
            p.paragraph_format.space_after = Pt(3)
            p.paragraph_format.keep_with_next = True  # 图与题注不分页
            # 学生端是竖版手机框、教师端登录页是窄卡片，按 8cm 宽；整页管理端截图 15.2cm
            name = src.rsplit("/", 1)[-1]
            narrow = name.startswith("s") or name in {"t01-login.png", "t02-first-change.png"}
            width = Cm(8.0) if name.startswith("s") else (Cm(10.0) if narrow else Cm(15.2))
            p.add_run().add_picture(src, width=width)
            cap = doc.add_paragraph()
            cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
            cap.paragraph_format.space_after = Pt(10)
            cr = cap.add_run(alt)
            set_run_font(cr, BODY_CN, BODY_EN, 9, color=GREY)
            i += 1
            continue

        # --- HTML 片段 ---
        if stripped.startswith("<"):
            if re.search(r"align=\"center\"", stripped):
                i += 1
                buf = []
                while i < n and not lines[i].strip().startswith("</div>"):
                    if lines[i].strip():
                        buf.append(lines[i].strip())
                    i += 1
                i += 1
                for b in buf:
                    p = doc.add_paragraph()
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    p.paragraph_format.space_after = Pt(2)
                    add_inline(p, b, size=9)
                    for r in p.runs:
                        r.font.color.rgb = GREY
            i += 1
            continue

        if stripped in ("<br/>", "<br>"):
            blank(doc, 10)
            i += 1
            continue

        # --- 正文 ---
        add_body(doc, stripped)
        i += 1

    flush_table()
    doc.save(out_path)
    print(f"OK -> {out_path}")


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    with open(src, encoding="utf-8") as f:
        build(f.read(), dst)
