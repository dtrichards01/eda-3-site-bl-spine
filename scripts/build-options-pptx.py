#!/usr/bin/env python3
"""Build widescreen Nokia 2026 toolkit slides: overlay options, RFC, diagrams.

Do NOT write docs/EDA-3-site-overlay-options-RFC.pptx — that file (and its
hardware diagram) is the hand-edited master. This script writes
docs/_generated-not-master.pptx unless EDA_PPTX_OUT is set to another path.

Theme: Documents/Custom Office Templates/Nokia 2026 - PPT toolkit_v2.14.potx
(© 2026 Nokia footer + logo). Do not restyle onto SelectedNokiaTemplate.potx.
"""
from __future__ import annotations

import io
import os
import re
import shutil
import tempfile
import zipfile
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Emu, Inches, Pt

# Nokia 2026 toolkit palette
NAVY = RGBColor(0x00, 0x11, 0x35)
BLUE = RGBColor(0x00, 0x5A, 0xFF)
FONT_HEAD = "Nokia Pure Headline"
FONT_HEAD_LIGHT = "Nokia Pure Headline Light"
FONT_TEXT = "Nokia Pure Text"
WAN = RGBColor(0x00, 0x2B, 0x6B)
C34 = RGBColor(0x0B, 0x8A, 0x8F)
UPLINK = RGBColor(0x3D, 0x5A, 0x80)
SILVER = RGBColor(0xC8, 0xCE, 0xD4)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
DARK = RGBColor(0x33, 0x33, 0x33)
MID = RGBColor(0x5C, 0x67, 0x70)
PALE = RGBColor(0xF4, 0xF6, 0xF8)
GREEN = RGBColor(0x0B, 0x7A, 0x3B)
RED = RGBColor(0xC0, 0x39, 0x2B)
AMBER = RGBColor(0xC4, 0x7B, 0x00)
TEAL = RGBColor(0x0D, 0x73, 0x7A)

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)

REPO = Path(__file__).resolve().parents[1]
def _first_existing(*candidates: Path) -> Path:
    for p in candidates:
        if p.exists():
            return p
    raise FileNotFoundError("none of: " + ", ".join(str(p) for p in candidates))


def _first_existing_or_none(*candidates: Path) -> Path | None:
    for p in candidates:
        if p.exists():
            return p
    return None


SRC_ASSETS = _first_existing_or_none(
    Path(r"C:\Users\darrenri\.cursor\projects\c-Users-darrenri-Documents-netbox-eda-lab\assets"),
    Path("/mnt/c/Users/darrenri/.cursor/projects/c-Users-darrenri-Documents-netbox-eda-lab/assets"),
)
ASSET_DIR = REPO / "docs" / "pptx-assets"
# Hand-edited master — never write here. Generated copies go elsewhere.
MASTER_PPTX = REPO / "docs" / "EDA-3-site-overlay-options-RFC.pptx"
OUT = Path(os.environ.get("EDA_PPTX_OUT", str(REPO / "docs" / "_generated-not-master.pptx")))
NOKIA_POTX = _first_existing_or_none(
    Path(r"C:\Users\darrenri\Documents\Custom Office Templates\Nokia 2026 - PPT toolkit_v2.14.potx"),
    Path("/mnt/c/Users/darrenri/Documents/Custom Office Templates/Nokia 2026 - PPT toolkit_v2.14.potx"),
)

IMAGES = {
    "opt1": "opt1-ibgp-one-fabric.png",
    "opt2": "opt2-three-fabrics.png",
    "opt3": "opt3-ebgp-ol-fail.png",
    "opt4": "opt4-bl-wan.png",
    "rfc7938": "rfc7938-path-hunting.png",
    "rfc7348": "rfc7348-vs-evpn.png",
    "rfc8365": "rfc8365-asbr-nhs.png",
}


def _emu(v) -> int:
    """PowerPoint rejects non-integer EMUs (e.g. cy="0.0" from Python 3 float division)."""
    if isinstance(v, Emu) or hasattr(v, "emu"):
        return int(v)
    return int(round(float(v)))


def _set_run(run, text, size=18, bold=False, color=DARK, font=FONT_TEXT):
    run.text = text
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    run.font.name = font


def add_rect(slide, l, t, w, h, fill):
    sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, _emu(l), _emu(t), _emu(w), _emu(h))
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    sh.line.fill.background()
    return sh


def add_round(slide, l, t, w, h, fill):
    sh = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, _emu(l), _emu(t), _emu(w), _emu(h))
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    sh.line.fill.background()
    return sh


def tb(shape, text, size=18, bold=False, color=WHITE, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.MIDDLE, font=FONT_TEXT):
    tf = shape.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.auto_size = None
    try:
        tf._txBody.bodyPr.set("anchor", {MSO_ANCHOR.MIDDLE: "ctr", MSO_ANCHOR.TOP: "t", MSO_ANCHOR.BOTTOM: "b"}.get(anchor, "ctr"))
    except Exception:
        pass
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    _set_run(r, text, size=size, bold=bold, color=color, font=font)
    return tf


def add_text_box(slide, l, t, w, h, text, size=16, bold=False, color=DARK, align=PP_ALIGN.LEFT, font=FONT_TEXT):
    box = slide.shapes.add_textbox(_emu(l), _emu(t), _emu(w), _emu(h))
    tf = box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    _set_run(r, text, size=size, bold=bold, color=color, font=font)
    return box


def bullets(slide, l, t, w, h, items, size=15, color=DARK):
    box = slide.shapes.add_textbox(_emu(l), _emu(t), _emu(w), _emu(h))
    tf = box.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.level = 0
        p.space_after = Pt(6)
        r = p.add_run()
        _set_run(r, "•  " + item, size=size, color=color)
    return box


def header_bar(slide, title, subtitle=None):
    """Title only — Nokia 2026 master supplies © 2026 Nokia + logo."""
    add_text_box(slide, Inches(0.61), Inches(0.18), Inches(12.12), Inches(0.46), title, size=24, bold=True, color=NAVY, font=FONT_HEAD)
    if subtitle:
        add_text_box(slide, Inches(0.61), Inches(0.58), Inches(12.12), Inches(0.34), subtitle, size=13, color=MID, font=FONT_TEXT)


def find_layout(prs, name: str):
    for lo in prs.slide_layouts:
        if lo.name == name:
            return lo
    raise KeyError(f"layout {name!r} not in template")


def new_slide(prs, dark: bool = False):
    name = "2.1 Blank dark" if dark else "1.1 Blank"
    try:
        layout = find_layout(prs, name)
    except KeyError:
        layout = prs.slide_layouts[0]
    return prs.slides.add_slide(layout)


def open_nokia_prs() -> Presentation:
    """python-pptx rejects .potx content type — copy and patch to .pptx."""
    if NOKIA_POTX is None:
        prs = Presentation()
        prs.slide_width = SLIDE_W
        prs.slide_height = SLIDE_H
        return prs
    tmp = Path(tempfile.mkdtemp(prefix="nokia-2026-")) / "toolkit.pptx"
    buf = io.BytesIO()
    with zipfile.ZipFile(NOKIA_POTX, "r") as zin, zipfile.ZipFile(buf, "w") as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "[Content_Types].xml":
                data = data.replace(
                    b"presentationml.template.main+xml",
                    b"presentationml.presentation.main+xml",
                )
            zout.writestr(item, data)
    tmp.write_bytes(buf.getvalue())
    prs = Presentation(str(tmp))
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H
    return prs


def add_line(slide, x1, y1, x2, y2, color, width_pt=2.25):
    x1, y1, x2, y2 = _emu(x1), _emu(y1), _emu(x2), _emu(y2)
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, x1, y1, x2, y2)
    c.line.color.rgb = color
    c.line.width = Pt(width_pt)
    return c


def add_pic(slide, path, l, t, w, h):
    return slide.shapes.add_picture(str(path), _emu(l), _emu(t), width=_emu(w), height=_emu(h))


def _inch(v) -> float:
    if hasattr(v, "emu"):
        return v.emu / 914400.0
    return float(v)


def add_outlined(slide, l, t, w, h, fill, line=NAVY, line_pt=1.1):
    box = add_round(slide, l, t, w, h, fill)
    box.line.color.rgb = line
    box.line.width = Pt(line_pt)
    return box


def add_dev(slide, l, t, w, h, name, sub="", fill=SILVER):
    add_outlined(slide, l, t, w, h, fill)
    if sub:
        add_text_box(slide, l, t + Inches(0.01), w, Inches(0.18), name, size=9, bold=True, color=NAVY, align=PP_ALIGN.CENTER)
        add_text_box(slide, l, t + Inches(0.18), w, Inches(0.18), sub, size=7, color=MID, align=PP_ALIGN.CENTER)
    else:
        add_text_box(slide, l, t, w, h, name, size=10, bold=True, color=NAVY, align=PP_ALIGN.CENTER)
    return {
        "l": l,
        "t": t,
        "w": w,
        "h": h,
        "cx": l + w // 2,
        "cy": t + h // 2,
        "top": t,
        "bot": t + h,
        "r": l + w,
    }


def bundle_line(slide, x1, y1, x2, y2, n, gap_in, color, width_pt=1.35):
    """n parallel connectors, offset on the perpendicular, for a 2×2 ISL bundle."""
    ax, ay, bx, by = _inch(x1), _inch(y1), _inch(x2), _inch(y2)
    dx, dy = bx - ax, by - ay
    length = (dx * dx + dy * dy) ** 0.5 or 1.0
    px, py = -dy / length, dx / length
    start = -(n - 1) / 2.0
    for i in range(n):
        o = (start + i) * gap_in
        add_line(
            slide,
            Inches(ax + px * o),
            Inches(ay + py * o),
            Inches(bx + px * o),
            Inches(by + py * o),
            color,
            width_pt,
        )


def _host_box(slide, l, t, w, h, title, note, fill, line):
    add_outlined(slide, l, t, w, h, fill, line, 1.15)
    add_text_box(slide, l, t + Inches(0.02), w, Inches(0.22), title, size=8, bold=True, color=NAVY, align=PP_ALIGN.CENTER)
    add_text_box(slide, l, t + Inches(0.22), w, Inches(0.16), note, size=7, color=MID, align=PP_ALIGN.CENTER)
    return {
        "l": l, "t": t, "w": w, "h": h,
        "cx": l + w // 2, "cy": t + h // 2,
        "top": t, "bot": t + h, "r": l + w,
    }


def _c34_pair(slide, a, b, axis):
    """Two intra-site SR-1 ISLs labelled 1/1/c3 and 1/1/c4."""
    if axis == "h":
        y3 = a["cy"] - Inches(0.07)
        y4 = a["cy"] + Inches(0.07)
        add_line(slide, a["r"], y3, b["l"], y3, C34, 2.2)
        add_line(slide, a["r"], y4, b["l"], y4, C34, 2.2)
        mx = a["r"] + (b["l"] - a["r"]) // 2 - Inches(0.26)
        add_text_box(slide, mx, y3 - Inches(0.16), Inches(0.52), Inches(0.14), "1/1/c3", size=7, bold=True, color=C34, align=PP_ALIGN.CENTER)
        add_text_box(slide, mx, y4 + Inches(0.01), Inches(0.52), Inches(0.14), "1/1/c4", size=7, bold=True, color=C34, align=PP_ALIGN.CENTER)
    else:
        x3 = a["cx"] - Inches(0.08)
        x4 = a["cx"] + Inches(0.08)
        add_line(slide, x3, a["bot"], x3, b["top"], C34, 2.2)
        add_line(slide, x4, a["bot"], x4, b["top"], C34, 2.2)
        add_text_box(slide, a["l"] - Inches(0.02), a["bot"] + Inches(0.02), a["w"], Inches(0.16), "1/1/c3  ·  1/1/c4", size=7, bold=True, color=C34, align=PP_ALIGN.CENTER)


def _uplinks(slide, leaves, spines, side):
    """Two ISLs per D5 to each local SR-1. side = how D5 faces the SR-1s."""
    for li, leaf in enumerate(leaves):
        for si, sp in enumerate(spines):
            ox = Inches(-0.08 if si == 0 else 0.08)
            if side == "down":
                add_line(slide, leaf["cx"] + ox, leaf["bot"], sp["cx"] + ox, sp["top"], UPLINK, 1.15)
            elif side == "up":
                add_line(slide, leaf["cx"] + ox, leaf["top"], sp["cx"] + ox, sp["bot"], UPLINK, 1.15)
            elif side == "right":
                add_line(slide, leaf["r"], leaf["cy"] + ox, sp["l"], sp["cy"] + ox, UPLINK, 1.15)
            else:
                add_line(slide, leaf["l"], leaf["cy"] + ox, sp["r"], sp["cy"] + ox, UPLINK, 1.15)


def _wan22(slide, spa, spb, side_a, side_b):
    for ia in (0, 1):
        for ib in (0, 1):
            pa, pb = spa[ia], spb[ib]
            off_a = Inches((ia - 0.5) * 0.14)
            off_b = Inches((ib - 0.5) * 0.14)
            ax, ay = {
                "bottom": (pa["cx"] + off_a, pa["bot"]),
                "top": (pa["cx"] + off_a, pa["top"]),
                "right": (pa["r"], pa["cy"] + off_a),
                "left": (pa["l"], pa["cy"] + off_a),
            }[side_a]
            bx, by = {
                "bottom": (pb["cx"] + off_b, pb["bot"]),
                "top": (pb["cx"] + off_b, pb["top"]),
                "right": (pb["r"], pb["cy"] + off_b),
                "left": (pb["l"], pb["cy"] + off_b),
            }[side_b]
            add_line(slide, ax, ay, bx, by, WAN, 1.15)


def hardware_slide(prs):
    """Generated hardware slide only — not the master. Master is the hand-edited slide 3 in docs/EDA-3-site-overlay-options-RFC.pptx."""
    s = new_slide(prs)
    header_bar(
        s,
        "Lab hardware — Site 2 right-to-left, Site 3 left-to-right",
        "Grey = D5  ·  SR-1 sits on the WAN edge  ·  1/1/c3 + 1/1/c4 = intra-site SR-1 ISLs  ·  WAN 2×2 on c5–c8",
    )
    add_rect(s, 0, Inches(0.98), SLIDE_W, Inches(6.24), PALE)
    d5_fill = RGBColor(0xB0, 0xB6, 0xBE)
    host_fill = RGBColor(0xE8, 0xEE, 0xF4)

    def col_pair(x, y0, dw, dh, gap, names, subs, fill):
        out = []
        y = y0
        for name, sub in zip(names, subs):
            out.append(add_dev(s, x, y, dw, dh, name, sub, fill))
            y += dh + gap
        return out

    # --- Site 1 (top, compact vertical: hosts → D5 → SR-1 WAN-down) ---
    s1_l, s1_t, s1_w, s1_h = Inches(4.72), Inches(1.06), Inches(3.90), Inches(2.38)
    add_outlined(s, s1_l, s1_t, s1_w, s1_h, WHITE, NAVY, 1.1)
    add_text_box(s, s1_l, s1_t + Inches(0.02), s1_w, Inches(0.18), "SITE 1", size=10, bold=True, color=NAVY, align=PP_ALIGN.CENTER)
    dw1, dh1, g1 = Inches(1.62), Inches(0.38), Inches(0.22)
    inner1 = s1_l + Inches(0.22)
    host_t = s1_t + Inches(0.24)
    leaf_t = s1_t + Inches(0.82)
    sp_t = s1_t + Inches(1.78)
    h1 = _host_box(s, inner1, host_t, Inches(1.72), dh1, "c1  AllActive LACP", "e1-5 + e1-6", host_fill, BLUE)
    h2 = _host_box(s, inner1 + dw1 + g1, host_t, Inches(1.52), dh1, "c2  single-home", "leaf-2 e1-5", WHITE, MID)
    s1_leaves = [
        add_dev(s, inner1, leaf_t, dw1, dh1, "D5  leaf-1", "e1-1..4 · e1-5/6", d5_fill),
        add_dev(s, inner1 + dw1 + g1, leaf_t, dw1, dh1, "D5  leaf-2", "e1-1..4 · e1-5/6", d5_fill),
    ]
    s1_spines = [
        add_dev(s, inner1, sp_t, dw1, dh1, "SR-1  spine-1", "c1/c9 D5 · c5–c8 WAN", SILVER),
        add_dev(s, inner1 + dw1 + g1, sp_t, dw1, dh1, "SR-1  spine-2", "c2/c10 D5 · c5–c8 WAN", SILVER),
    ]
    _c34_pair(s, s1_spines[0], s1_spines[1], "h")
    _uplinks(s, s1_leaves, s1_spines, "down")
    add_line(s, h1["cx"] - Inches(0.18), h1["bot"], s1_leaves[0]["cx"], s1_leaves[0]["top"], BLUE, 1.2)
    add_line(s, h1["cx"] + Inches(0.18), h1["bot"], s1_leaves[1]["cx"], s1_leaves[1]["top"], BLUE, 1.2)
    add_line(s, h2["cx"], h2["bot"], s1_leaves[1]["cx"] + Inches(0.22), s1_leaves[1]["top"], MID, 1.1)

    # --- Site 2 (left): right-to-left = hosts | D5 | SR-1 (WAN on the right) ---
    s2_l, s2_t, s2_w, s2_h = Inches(0.12), Inches(3.54), Inches(5.70), Inches(3.22)
    add_outlined(s, s2_l, s2_t, s2_w, s2_h, WHITE, NAVY, 1.1)
    add_text_box(s, s2_l, s2_t + Inches(0.04), s2_w, Inches(0.20), "SITE 2  ·  right → left  ·  WAN on SR-1 edge", size=10, bold=True, color=NAVY, align=PP_ALIGN.CENTER)
    dw2, dh2, rg = Inches(1.48), Inches(0.48), Inches(0.72)
    y0 = s2_t + Inches(0.36)
    x_host, x_d5, x_sr = s2_l + Inches(0.18), s2_l + Inches(2.10), s2_l + Inches(4.02)
    s2_hosts = [
        _host_box(s, x_host, y0, dw2, dh2, "c3  SingleActive", "e1-5 + e1-6", host_fill, BLUE),
        _host_box(s, x_host, y0 + dh2 + rg, dw2, dh2, "c4  single-home", "leaf-4 e1-5", WHITE, MID),
    ]
    s2_leaves = col_pair(x_d5, y0, dw2, dh2, rg, ("D5  leaf-3", "D5  leaf-4"), ("e1-1..4 · e1-5/6", "e1-1..4 · e1-5/6"), d5_fill)
    s2_spines = col_pair(x_sr, y0, dw2, dh2, rg, ("SR-1  spine-3", "SR-1  spine-4"), ("c1/c9 · WAN c5–c8", "c2/c10 · WAN c5–c8"), SILVER)
    _c34_pair(s, s2_spines[0], s2_spines[1], "v")
    _uplinks(s, s2_leaves, s2_spines, "right")
    add_line(s, s2_hosts[0]["r"], s2_hosts[0]["cy"], s2_leaves[0]["l"], s2_leaves[0]["cy"], BLUE, 1.2)
    add_line(s, s2_hosts[0]["r"], s2_hosts[0]["cy"] + Inches(0.08), s2_leaves[1]["l"], s2_leaves[1]["cy"], BLUE, 1.2)
    add_line(s, s2_hosts[1]["r"], s2_hosts[1]["cy"], s2_leaves[1]["l"], s2_leaves[1]["cy"] + Inches(0.10), MID, 1.1)

    # --- Site 3 (right): left-to-right = SR-1 | D5 | hosts (WAN on the left) ---
    s3_l, s3_t, s3_w, s3_h = Inches(7.50), Inches(3.54), Inches(5.70), Inches(3.22)
    add_outlined(s, s3_l, s3_t, s3_w, s3_h, WHITE, NAVY, 1.1)
    add_text_box(s, s3_l, s3_t + Inches(0.04), s3_w, Inches(0.20), "SITE 3  ·  left → right  ·  WAN on SR-1 edge", size=10, bold=True, color=NAVY, align=PP_ALIGN.CENTER)
    x_sr3, x_d53, x_h3 = s3_l + Inches(0.18), s3_l + Inches(2.10), s3_l + Inches(4.02)
    s3_spines = col_pair(x_sr3, y0, dw2, dh2, rg, ("SR-1  spine-5", "SR-1  spine-6"), ("c1/c9 · WAN c5–c8", "c2/c10 · WAN c5–c8"), SILVER)
    s3_leaves = col_pair(x_d53, y0, dw2, dh2, rg, ("D5  leaf-5", "D5  leaf-6"), ("e1-1..4 · e1-5/6", "e1-1..4 · e1-5/6"), d5_fill)
    s3_hosts = [
        _host_box(s, x_h3, y0, dw2, dh2, "c5  AllActive LACP", "e1-5 + e1-6", host_fill, BLUE),
        _host_box(s, x_h3, y0 + dh2 + rg, dw2, dh2, "c6  single-home", "leaf-6 e1-5", WHITE, MID),
    ]
    _c34_pair(s, s3_spines[0], s3_spines[1], "v")
    _uplinks(s, s3_leaves, s3_spines, "left")
    add_line(s, s3_leaves[0]["r"], s3_leaves[0]["cy"], s3_hosts[0]["l"], s3_hosts[0]["cy"], BLUE, 1.2)
    add_line(s, s3_leaves[1]["r"], s3_leaves[1]["cy"], s3_hosts[0]["l"], s3_hosts[0]["cy"] + Inches(0.08), BLUE, 1.2)
    add_line(s, s3_leaves[1]["r"], s3_leaves[1]["cy"] + Inches(0.10), s3_hosts[1]["l"], s3_hosts[1]["cy"], MID, 1.1)

    # WAN 2×2: Site 1 down into the centre channel; Site 2 right / Site 3 left
    _wan22(s, s1_spines, s2_spines, "bottom", "right")
    _wan22(s, s1_spines, s3_spines, "bottom", "left")
    _wan22(s, s2_spines, s3_spines, "right", "left")
    add_text_box(s, Inches(5.88), Inches(4.55), Inches(1.56), Inches(0.28), "WAN 2×2", size=11, bold=True, color=WAN, align=PP_ALIGN.CENTER)
    add_text_box(s, Inches(5.82), Inches(4.82), Inches(1.68), Inches(0.52), "S1↔S2 c5–c6\nS1↔S3 / S2↔S3\nc7–c8", size=8, color=WAN, align=PP_ALIGN.CENTER)

    add_text_box(
        s,
        Inches(0.18),
        Inches(6.84),
        Inches(12.95),
        Inches(0.32),
        "Site 2: hosts ← D5 ← SR-1 (WAN).  Site 3: SR-1 (WAN) → D5 → hosts.  c3/c4 = intra-site SR-1 ISLs (not client-3/4, not a 4th Fabric).  Do not LACP on c3 (SingleActive).",
        size=10,
        color=DARK,
    )
    return s


def options_summary_slide(prs):
    """Map of lab options 1–4 plus theoretical Option 5."""
    s = new_slide(prs)
    header_bar(
        s,
        "Overlay options — same cables",
        "Do not mix models. Options 1–4 were lab-tested. Option 5 is theoretical DCI stitch.",
    )
    cards = [
        (
            BLUE,
            GREEN,
            "Option 1",
            "One Fabric, iBGP overlay",
            "D5 = NVE / borderleaf   ·   SR-1 = Clos spine / RR",
            "eBGP underlay, shared spine ASN 101. Overlay iBGP EVPN AS 65500; all six SR-1s are route reflectors.",
            "Type-5 NH = D5 VTEP",
            "Passed (snapshot)",
        ),
        (
            BLUE,
            GREEN,
            "Option 2",
            "Three Fabrics, iBGP overlay",
            "Per-site Clos + local RR   ·   WAN is interconnect",
            "D5s peer only the local SR-1 pair. WAN eBGP underlay. Overlay is iBGP EVPN: local RR, then RR–RR iBGP. Stretched L2 + AllActive ESI MH proven (Type-1 at remote D5s).",
            "Type-5 NH = D5 VTEP  ·  L2 Type-1/4 via RR",
            "L3 + L2 passed",
        ),
        (
            RED,
            RED,
            "Option 3",
            "eBGP overlay on Clos spines",
            "D5 = NVE   ·   SR-1 = shared-ASN spine",
            "One Fabric, EVPN on the same eBGP ISLs. SROS spine next-hop-self rewrites Type-5 to the spine.",
            "Type-5 NH = spine  →  FAIL",
            "Did not pass",
        ),
        (
            TEAL,
            GREEN,
            "Option 4  ·  LIVE",
            "SROS as borderleaf / GW · eBGP overlay",
            "D5 = leaf   ·   SR-1 = unique-ASN wan / BL",
            "No spines: selector. eBGP underlay and eBGP overlay, no RR. Working eBGP-overlay pattern — not RFC 7938 Clos.",
            "Type-5 NH = D5 VTEP",
            "Passed  ·  live on Talos",
        ),
    ]
    positions = [
        (Inches(0.32), Inches(1.10)),
        (Inches(6.78), Inches(1.10)),
        (Inches(0.32), Inches(3.42)),
        (Inches(6.78), Inches(3.42)),
    ]
    cw, ch = Inches(6.22), Inches(2.22)
    for (accent, status_color, num, title, roles, body, nh, status), (x, y) in zip(cards, positions):
        add_round(s, x, y, cw, ch, WHITE)
        add_rect(s, x, y, Inches(0.12), ch, accent)
        add_text_box(s, x + Inches(0.28), y + Inches(0.06), Inches(4.3), Inches(0.26), num, size=14, bold=True, color=accent)
        add_text_box(
            s,
            x + Inches(3.35),
            y + Inches(0.08),
            Inches(2.7),
            Inches(0.24),
            status,
            size=10,
            bold=True,
            color=status_color,
            align=PP_ALIGN.RIGHT,
        )
        add_text_box(s, x + Inches(0.28), y + Inches(0.30), Inches(5.7), Inches(0.28), title, size=14, bold=True, color=NAVY)
        add_text_box(s, x + Inches(0.28), y + Inches(0.56), Inches(5.7), Inches(0.24), roles, size=11, color=MID)
        add_text_box(s, x + Inches(0.28), y + Inches(0.80), Inches(5.7), Inches(0.88), body, size=12, color=DARK)
        add_text_box(s, x + Inches(0.28), y + Inches(1.72), Inches(5.7), Inches(0.36), nh, size=12, bold=True, color=NAVY)

    add_outlined(s, Inches(0.32), Inches(5.72), Inches(12.68), Inches(1.38), WHITE, AMBER, 1.5)
    add_rect(s, Inches(0.32), Inches(5.72), Inches(0.12), Inches(1.38), AMBER)
    add_text_box(s, Inches(0.60), Inches(5.78), Inches(8.5), Inches(0.28), "Option 5  ·  theoretical  ·  not lab-tested", size=14, bold=True, color=AMBER)
    add_text_box(s, Inches(9.4), Inches(5.80), Inches(3.3), Inches(0.24), "RFC 9014 stitch", size=12, bold=True, color=GREEN, align=PP_ALIGN.RIGHT)
    add_text_box(
        s,
        Inches(0.60),
        Inches(6.08),
        Inches(12.1),
        Inches(0.90),
        "SR-1s are DCI gateways (EDA borderleaf role is fine). D5s stay NVEs. Three EVPN domains, stitched at the SR-1s "
        "(RFC 9014 GW / RT rewrite / RIC) — not one stretched VNET and not a 4th underlay Fabric. Closest of these models to 9014, 7432, 8365.",
        size=13,
        color=DARK,
    )
    return s


def option5_slides(prs):
    """Theoretical DCI stitch — same iron, RFC-shaped interconnect."""
    s = new_slide(prs)
    header_bar(
        s,
        "Option 5 — SR-1 as DCI stitch (theoretical)",
        "Same cables  ·  SR-1 stays EDA borderleaf  ·  the job is interconnect, not WAN-core overlay PE",
    )
    add_round(s, Inches(0.35), Inches(1.15), Inches(12.6), Inches(1.15), PALE)
    bullets(s, Inches(0.50), Inches(1.22), Inches(12.3), Inches(1.0), [
        "Keep D5s as NVEs. Treat the six SR-1s as DCI GWs that stitch per-site EVPN domains (tenant GW, RT rewrite, or EDA RouterInterconnect).",
        "Not a 4th Fabric for underlay. Not Option 4’s single EVPN domain with GWs that are also the WAN core.",
    ], size=14)

    cols = [
        (Inches(0.35), RED, "Option 4 (live) — GW as WAN core", [
            "One EVPN domain across three sites.",
            "SR-1 = unique-ASN borderleaf / wan.",
            "eBGP overlay; no RR; NH = D5 VTEP.",
            "GWs carry WAN 2×2 and the overlay.",
            "RFC 9014 Partial — GW numbering, but not DC interconnect procedures.",
            "RFC 9469 Partial — no Clos spine tier.",
            "RFC 7938 No — unique ASN, no shared Tier-1.",
        ]),
        (Inches(6.78), GREEN, "Option 5 (theory) — dedicated DCI stitch", [
            "Three EVPN domains (one per site).",
            "SR-1 = DCI GW; EDA role can still be borderleaf.",
            "iBGP + RR inside each site; stitch at the GW.",
            "WAN 2×2 is interconnect underlay only.",
            "RFC 9014 Align — join DCs with GWs, not stretch Clos.",
            "RFC 7432 / 8365 Align — PE NH inside the DC; no Option B NHS.",
            "RFC 9469 Partial — D5–GW leaf–BL; still no extra spine.",
        ]),
    ]
    for x, color, title, items in cols:
        add_round(s, x, Inches(2.45), Inches(6.18), Inches(4.55), PALE)
        add_rect(s, x, Inches(2.45), Inches(6.18), Inches(0.42), color)
        add_text_box(s, x + Inches(0.18), Inches(2.50), Inches(5.85), Inches(0.34), title, size=14, bold=True, color=WHITE)
        bullets(s, x + Inches(0.18), Inches(3.00), Inches(5.8), Inches(3.8), items, size=13)

    s = new_slide(prs)
    header_bar(
        s,
        "Option 5 — why this is closer to the RFCs",
        "9014 / 9469 / 7432 / 8365 describe interconnect of DCs, not stretching one Clos over WAN",
    )
    add_round(s, Inches(0.4), Inches(1.20), Inches(12.5), Inches(2.35), PALE)
    add_text_box(s, Inches(0.55), Inches(1.28), Inches(12.2), Inches(0.32), "What “stitch” means on this hardware", size=16, bold=True, color=NAVY)
    bullets(s, Inches(0.55), Inches(1.65), Inches(12.2), Inches(1.8), [
        "Each site is its own EVPN domain: D5 NVEs, local iBGP overlay. SR-1s do not rewrite Type-5 to themselves as Clos spines.",
        "Cross-site is a gateway function (RFC 9014): MAC-VRF / IRB / RT-import at the SR-1, or EDA RIC between VNETs — not one vnet-1 flooded over WAN iBGP.",
        "Same lab cables. Role change is control-plane and service, not more ISLs and not a 4th underlay Fabric.",
    ], size=14)
    add_round(s, Inches(0.4), Inches(3.70), Inches(6.1), Inches(3.25), PALE)
    add_rect(s, Inches(0.4), Inches(3.70), Inches(6.1), Inches(0.40), GREEN)
    add_text_box(s, Inches(0.55), Inches(3.74), Inches(5.8), Inches(0.32), "Closer to standards / best practice", size=14, bold=True, color=WHITE)
    bullets(s, Inches(0.55), Inches(4.20), Inches(5.8), Inches(2.6), [
        "RFC 9014 Align — DC GW interconnect.",
        "RFC 7432 Align — originating PE stays NH inside the DC.",
        "RFC 8365 Align — NVE at the edge; no §10.2 ASBR NHS.",
        "RFC 9469 Partial — per-site fabric; WAN is DCI not Clos.",
    ], size=13)
    add_round(s, Inches(6.8), Inches(3.70), Inches(6.1), Inches(3.25), PALE)
    add_rect(s, Inches(6.8), Inches(3.70), Inches(6.1), Inches(0.40), AMBER)
    add_text_box(s, Inches(6.95), Inches(3.74), Inches(5.8), Inches(0.32), "Still theoretical on this lab", size=14, bold=True, color=WHITE)
    bullets(s, Inches(6.95), Inches(4.20), Inches(5.8), Inches(2.6), [
        "Not deployed. No fail-matrix result.",
        "Needs RIC / RT stitch / tenant GW design.",
        "No extra spine — D5–SR-1 is still leaf–BL.",
        "RFC 7938 still No at the GW layer (unique ASN).",
    ], size=13)


def picture_slide(prs, title, subtitle, img_path, caption=None):
    slide = new_slide(prs)
    header_bar(slide, title, subtitle)
    top = Inches(1.12)
    bottom = Inches(6.90)
    left = Inches(0.28)
    width = Inches(12.77)
    height = bottom - top
    slide.shapes.add_picture(str(img_path), _emu(left), _emu(top), width=_emu(width), height=_emu(height))
    if caption:
        add_text_box(slide, Inches(0.4), Inches(6.88), Inches(12.5), Inches(0.32), caption, size=11, color=MID)
    return slide


def style_table(table, header_fill=NAVY):
    for cell in table.rows[0].cells:
        cell.fill.solid()
        cell.fill.fore_color.rgb = header_fill
        for p in cell.text_frame.paragraphs:
            p.alignment = PP_ALIGN.CENTER
            for r in p.runs:
                r.font.bold = True
                r.font.size = Pt(11)
                r.font.color.rgb = WHITE
                r.font.name = "Calibri"
    for i in range(1, len(table.rows)):
        row = table.rows[i]
        bg = WHITE if i % 2 else PALE
        for j, cell in enumerate(row.cells):
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            for p in cell.text_frame.paragraphs:
                for r in p.runs:
                    r.font.size = Pt(11)
                    r.font.color.rgb = DARK
                    r.font.name = "Calibri"
                    if j == 0:
                        r.font.bold = True


def fill_cell(cell, text, size=11, bold=False, color=DARK, align=PP_ALIGN.LEFT):
    cell.text_frame.clear()
    cell.text_frame.word_wrap = True
    p = cell.text_frame.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    _set_run(r, text, size=size, bold=bold, color=color)


def sanitize_pptx(path: Path) -> int:
    """Rewrite any remaining float EMUs to ints so PowerPoint will open the file."""
    emu_re = re.compile(r'\b(cx|cy|x|y)="(-?\d+\.\d+)"')
    changed = 0
    buf = io.BytesIO()
    with zipfile.ZipFile(path, "r") as zin, zipfile.ZipFile(buf, "w") as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename.endswith(".xml"):
                text = data.decode("utf-8")

                def repl(m: re.Match[str]) -> str:
                    nonlocal changed
                    changed += 1
                    return f'{m.group(1)}="{int(round(float(m.group(2))))}"'

                text = emu_re.sub(repl, text)
                data = text.encode("utf-8")
            zout.writestr(item, data, compress_type=item.compress_type)
    if changed:
        path.write_bytes(buf.getvalue())
    return changed


def copy_assets():
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    missing = []
    for key, name in IMAGES.items():
        src = (SRC_ASSETS / name) if SRC_ASSETS is not None else None
        dst = ASSET_DIR / name
        if src is not None and src.exists():
            shutil.copy2(src, dst)
        elif dst.exists():
            pass
        else:
            missing.append(str(src or dst))
    if missing:
        raise FileNotFoundError("Missing diagrams:\n" + "\n".join(missing))
    return {k: ASSET_DIR / v for k, v in IMAGES.items()}


def appendix_option2_l2(prs):
    """Appendix after the main close: L2 MH, extra CRs, lab results. Placeholder slides included."""
    # Divider
    s = new_slide(prs, dark=True)
    add_rect(s, 0, 0, Inches(0.18), SLIDE_H, BLUE)
    add_text_box(s, Inches(0.8), Inches(2.15), Inches(11.5), Inches(0.45), "APPENDIX", size=16, bold=True, color=BLUE, font=FONT_TEXT)
    add_text_box(s, Inches(0.8), Inches(2.65), Inches(11.5), Inches(1.2), "Option 2 — L2 multi-homing", size=36, bold=True, color=WHITE, font=FONT_HEAD_LIGHT)
    add_text_box(
        s,
        Inches(0.8),
        Inches(4.05),
        Inches(11.5),
        Inches(1.1),
        "Stretched BD  ·  AllActive ESI  ·  extra CRs after integrate  ·  lab results 2026-08-27",
        size=18,
        color=RGBColor(0xB8, 0xC4, 0xD6),
        font=FONT_TEXT,
    )
    add_text_box(
        s,
        Inches(0.8),
        Inches(5.50),
        Inches(11.5),
        Inches(0.7),
        "Same cables as the rest of this briefing. Overlay stays iBGP RR–RR so Type-1/4 can leave the site.",
        size=14,
        color=WHITE,
        font=FONT_TEXT,
    )

    # L2 specifics
    s = new_slide(prs)
    header_bar(s, "Appendix — L2 service on Option 2", "VirtualNetwork vnet-l2  ·  one BD across three sites  ·  ESI LAG on c1 / c3 / c5")
    add_round(s, Inches(0.35), Inches(1.12), Inches(12.6), Inches(2.05), PALE)
    bullets(s, Inches(0.50), Inches(1.18), Inches(12.3), Inches(1.92), [
        "CR: VirtualNetwork vnet-l2. Bridge domain bd-l2 type EVPNVXLAN. VLAN null on label eda.nokia.com/vnet-l2=vlan-bd-l2. No IRB, no routed interfaces.",
        "Hosts: client-1/3/5 bond0 addresses 172.16.100.1 / .3 / .5 in the same subnet, no gateway. Site /24 IRB addresses on vnet-1 stay separate — do not dual-label Null LAGs onto both VNETs.",
        "ESI LAGs: lag-client-1-site-1 (leaf-1 e1-5 + leaf-2 e1-6), lag-client-3-site-2 (leaf-3+4), lag-client-5-site-3 (leaf-5+6). Delete the six standalone member Interface CRs first.",
        "This pass: all three AllActive LACP + host 802.3ad (exception to the usual “do not LACP c3” SingleActive rule). LACP has no partner until LAG CRs exist.",
    ], size=13)

    add_round(s, Inches(0.35), Inches(3.32), Inches(6.18), Inches(3.55), PALE)
    add_rect(s, Inches(0.35), Inches(3.32), Inches(6.18), Inches(0.40), GREEN)
    add_text_box(s, Inches(0.52), Inches(3.36), Inches(5.85), Inches(0.32), "AllActive (this L2 pass)", size=14, bold=True, color=WHITE)
    bullets(s, Inches(0.50), Inches(3.82), Inches(5.85), Inches(2.90), [
        "Both PEs forward. Host bond 802.3ad hashes across members.",
        "Needs EVPN Type-1 aliasing at remote NVEs so the remote PE can load-share to either VTEP in the ESI.",
        "Type-4 (ES-import RT) is exchanged between the two PEs of the same ESI for DF election — not advertised as a remote-site route.",
        "Usual production note: LACP + AllActive on a SingleActive design black-holes hashed flows to the non-DF. This pass overrode that on purpose.",
    ], size=12)

    add_round(s, Inches(6.78), Inches(3.32), Inches(6.18), Inches(3.55), PALE)
    add_rect(s, Inches(6.78), Inches(3.32), Inches(6.18), Inches(0.40), AMBER)
    add_text_box(s, Inches(6.95), Inches(3.36), Inches(5.85), Inches(0.32), "SingleActive (normal c3)", size=14, bold=True, color=WHITE)
    bullets(s, Inches(6.93), Inches(3.82), Inches(5.85), Inches(2.90), [
        "Only the DF forwards. Host should be active-backup (primary toward preferred DF), not 802.3ad.",
        "CR: lag type Static, multihoming mode SingleActive, preferredActiveNode set.",
        "Do not LACP c3 in that mode: both members stay in one aggregator and traffic hashed to the non-DF is dropped.",
        "L3 vnet-1 in this lab still uses c3 SingleActive for day-to-day dataplane tests.",
    ], size=12)

    # EVPN types
    s = new_slide(prs)
    header_bar(s, "Appendix — EVPN types on Option 2 L2", "What is originated, where it is used, and what remote sites actually install")
    rows = [
        ["Type", "What it is", "Where it appears in this lab"],
        ["1  EAD/ES", "Ethernet Auto-Discovery per ES / EVI. Aliasing (tag 0) + MAX-ET mass-withdraw.", "Used on remote D5s for all three ESIs. Aliasing label 200. Proves MH reachability across sites."],
        ["2  MAC/IP", "MAC (and optional IP) advertisement for the BD.", "Remote sites: MAC of 172.16.100.x behind the remote ESI. L2 forwarding."],
        ["4  ES", "Ethernet Segment route. ES-import RT — only PEs of that ESI import it.", "Same-ESI only (pair-leaf DF). A remote-site D5 does not install Type-4 for a foreign ESI. That is RFC-correct, not a leak failure."],
        ["5  IP prefix", "IP-VRF / IRB prefix (L3).", "vnet-1 only. Not originated by vnet-l2 (no IRB)."],
    ]
    table = s.shapes.add_table(len(rows), 3, Inches(0.32), Inches(1.15), Inches(12.7), Inches(4.35)).table
    for i, w in enumerate([1.55, 4.55, 6.60]):
        table.columns[i].width = Inches(w)
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            fill_cell(table.cell(i, j), val, size=11 if i == 0 else 10, bold=(i == 0 or j == 0), color=WHITE if i == 0 else DARK)
    style_table(table)
    add_round(s, Inches(0.32), Inches(5.65), Inches(12.7), Inches(1.28), PALE)
    bullets(s, Inches(0.48), Inches(5.72), Inches(12.4), Inches(1.12), [
        "D5 BGP neighbors = local RRs only. Inter-site Type-1/2 is reflected RR → RR (iBGP AS 65500), then down to the remote leaves.",
        "SRL: sr_cli show network-instance default protocols bgp routes evpn route-type 1 summary — omit summary and SRL drops into a submenu.",
        "Option 4 eBGP overlay does not carry Type-1/4 on SROS in this lab — that is why L2 MH is an Option 1/2 result, not Option 4.",
    ], size=12)

    # Extra CRs table
    s = new_slide(prs)
    header_bar(s, "Appendix — extra CRs after integrate (Option 2)", "Pools already in the namespace. No 4th Fabric, no RIC, no Configlet.")
    rows = [
        ["Kind", "Name / count", "Role"],
        ["Labels", "TopoNode role + site", "D5 = borderleaf; SR-1 = spine; site-1/2/3"],
        ["Labels", "TopoLink intra + WAN", "intra: role=interSwitch,site=; WAN: isl=wan-interSwitch (ID only)"],
        ["Fabric ×3", "fabric-site-1/2/3", "iBGP overlay 65500; cluster 10.0.0.1 / .2 / .3; local RR only"],
        ["Policy ×2", "wan-interswitch-export / import", "Accept-all IPv4/IPv6 for WAN eBGP. Not EVPN."],
        ["DefaultBGPGroup", "bgpgroup-ebgp-wan-interswitch", "IPv4/IPv6, no EVPN, no localAS/peerAS (ASNs come from each ISL)"],
        ["ISL ×12", "wan-s* (2×2 mesh)", "eBGP underlay. local/remote AS from live Fabric.status.spineNodes"],
        ["DefaultBGPGroup", "bgpgroup-ibgp-evpn-rr-rr", "EVPN only, AS 65500, omit nextHopSelf (SROS BGP #12)"],
        ["DefaultBGPPeer ×24", "rr-rr-<a>-to-<b>", "RR–RR iBGP EVPN. peerIP = live DefaultRouter system IP"],
        ["Interface ×3 LAG", "lag-client-1/3/5-site-*", "AllActive LACP this pass. Delete 6 member Interface CRs first"],
        ["VirtualNetwork", "vnet-l2", "BD bd-l2 EVPNVXLAN; vlan null; selector vnet-l2=vlan-bd-l2"],
    ]
    table = s.shapes.add_table(len(rows), 3, Inches(0.28), Inches(1.12), Inches(12.78), Inches(5.80)).table
    for i, w in enumerate([2.15, 3.55, 7.08]):
        table.columns[i].width = Inches(w)
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            fill_cell(table.cell(i, j), val, size=10 if i else 11, bold=(i == 0 or j == 0), color=WHITE if i == 0 else DARK)
    style_table(table)

    # Apply order / pitfalls
    s = new_slide(prs)
    header_bar(s, "Appendix — apply order and pitfalls", "scripts/eda-apply-option2.sh  ·  WAN ASNs rewritten every Fabric create")
    cols = [
        (Inches(0.35), BLUE, "Apply order (after clab-connector integrate)", [
            "1. Label TopoNodes (D5 borderleaf, SR-1 spine) and intra TopoLinks by site.",
            "2. Label WAN TopoLinks isl=wan-interSwitch — identification only; site Fabrics must not select them.",
            "3. Apply three Fabric CRs. Wait for status.spineNodes[].underlayAutonomousSystem.",
            "4. Apply WAN policies + bgpgroup-ebgp-wan-interswitch. Rewrite ISL YAML from live ASNs, then apply 12 ISLs. ISL must set bgp.bgpGroup.",
            "5. Build 24 RR–RR DefaultBGPPeer CRs from live system IPs (edactl DefaultRouter). Apply group + peers. Expect 24 Established.",
            "6. Delete six member Interface CRs. Apply three LAG CRs. Apply vnet-l2. Add 172.16.100.x on bond0.",
        ]),
        (Inches(6.78), RED, "Do not", [
            "Reuse WAN ISL ASNs from a previous rebuild — asn-pool reallocates.",
            "Set localAS/peerAS on the WAN eBGP group (per-site ASNs differ).",
            "Enable EVPN on the WAN eBGP group (overlay is RR–RR iBGP).",
            "Set nextHopSelf on RR–RR peers (SROS BGP #12).",
            "Add a 4th Fabric, RIC, or Configlet.",
            "Dual-attach the same Null LAG to vnet-1 and vnet-l2.",
            "Treat clab exec as a shell — ip route add … || true fails (|| is garbage).",
            "Hard-code spine system IPs in RR–RR YAML; read them from edactl.",
        ]),
    ]
    for x, color, title, items in cols:
        add_round(s, x, Inches(1.15), Inches(6.18), Inches(5.75), PALE)
        add_rect(s, x, Inches(1.15), Inches(6.18), Inches(0.42), color)
        add_text_box(s, x + Inches(0.16), Inches(1.20), Inches(5.85), Inches(0.34), title, size=13, bold=True, color=WHITE)
        bullets(s, x + Inches(0.16), Inches(1.68), Inches(5.85), Inches(5.05), items, size=12)

    # Test results table
    s = new_slide(prs)
    header_bar(s, "Appendix — L2 test results (2026-08-27)", "vnet-l2 Up  ·  three AllActive LAGs Up  ·  ping 172.16.100.{1,3,5}  ·  scripts/eda-fail-matrix-l2.sh")
    rows = [
        ["Case", "Injection", "c1↔c3", "c1↔c5", "c3↔c5", "Result"],
        ["F0", "Baseline AllActive MH", "OK", "OK", "OK", "Six-way 0% loss"],
        ["F1", "leaf-1 e1-1 down (1 of 4)", "OK", "OK", "OK", "Pass"],
        ["F2", "leaf-1 e1-1+e1-2 (2 of 4)", "OK", "OK", "OK", "Pass"],
        ["F2iso", "leaf-1 all 4 uplinks down; e1-5 still up", "OK*", "FAIL", "OK", "Expected isolation — see next slide"],
        ["F2iso-edge", "F2iso + shut leaf-1 e1-5", "OK", "OK", "OK", "Pass — c1 uses surviving PE"],
        ["F9", "leaf-1 e1-5 down (c1 LAG member)", "OK", "OK", "OK", "Pass"],
        ["F10", "leaf-3 e1-5 down (c3 LAG member)", "OK", "OK", "OK", "Pass"],
        ["F0-end", "Restored baseline", "OK", "OK", "OK", "Lab restored"],
        ["F4–F6", "SROS veth down", "—", "—", "—", "Skipped (srsim ports stay up)"],
    ]
    table = s.shapes.add_table(len(rows), 6, Inches(0.22), Inches(1.12), Inches(12.90), Inches(5.80)).table
    widths = [1.35, 3.55, 1.15, 1.15, 1.15, 4.55]
    for i, w in enumerate(widths):
        table.columns[i].width = Inches(w)
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            fill_cell(
                table.cell(i, j),
                val,
                size=10 if i else 11,
                bold=(i == 0 or j == 0),
                color=WHITE if i == 0 else DARK,
                align=PP_ALIGN.CENTER if j else PP_ALIGN.LEFT,
            )
    style_table(table)
    for i, row in enumerate(rows):
        if i == 0:
            continue
        for j, val in enumerate(row):
            color = None
            if "FAIL" in val:
                color = RED
            elif val in ("OK", "Pass", "Six-way 0% loss", "Lab restored", "Pass — c1 uses surviving PE"):
                color = GREEN
            if color is None:
                continue
            for p in table.cell(i, j).text_frame.paragraphs:
                for r in p.runs:
                    r.font.color.rgb = color

    # F2iso + Type-1/4 notes
    s = new_slide(prs)
    header_bar(s, "Appendix — F2iso and Type-1/4 reads", "Isolating a MH PE without shutting the ESI member leaves a black-hole path")
    add_round(s, Inches(0.35), Inches(1.15), Inches(12.6), Inches(2.55), PALE)
    add_text_box(s, Inches(0.52), Inches(1.22), Inches(12.3), Inches(0.32), "F2iso vs F2iso-edge", size=16, bold=True, color=NAVY)
    bullets(s, Inches(0.52), Inches(1.58), Inches(12.3), Inches(2.00), [
        "F2iso: all four leaf-1 uplinks down, ESI member e1-5 still up. Host LACP still hashes some c1 traffic onto leaf-1. That PE has no fabric path → c1↔c5 and return c3→c1 fail. c3↔c5 (other sites) stay up. c1→c3 can still succeed depending on hash.",
        "F2iso-edge: same isolation plus shut leaf-1 e1-5. LAG minLinks=1; c1 uses only leaf-2. All six pings OK.",
        "F9/F10: shutting one LAG member while the PE still has uplinks is a clean AllActive failover.",
    ], size=13)

    add_round(s, Inches(0.35), Inches(3.85), Inches(12.6), Inches(3.05), PALE)
    add_text_box(s, Inches(0.52), Inches(3.92), Inches(12.3), Inches(0.32), "Type-1 / Type-4 (this rebuild — IPs will change next Fabric create)", size=16, bold=True, color=NAVY)
    bullets(s, Inches(0.52), Inches(4.28), Inches(12.3), Inches(2.50), [
        "ESI this pass: c1 00:fe:2f:aa:00:00:02:00:00:00 · c3 …:03:… · c5 …:01:…  (EDA-allocated; do not reuse as constants).",
        "Remote D5s: Type-1 EAD from all three ESIs used (aliasing tag=0 + MAX-ET). That is the MH proof across sites.",
        "Type-4: each PE installs the pair-leaf ES route only (ES-import RT). Absence of remote-site Type-4 is expected.",
        "Spine underlay ASNs this rebuild were 101 / 104 / 106. Next Fabric create will differ — scripts/eda-sync-wan-isl-asns.py is the source of truth.",
    ], size=13)

    # Placeholder: captures
    s = new_slide(prs)
    header_bar(s, "Appendix — placeholder: CLI / EQL captures", "Drop screenshots or paste outputs here")
    add_outlined(s, Inches(0.35), Inches(1.18), Inches(6.18), Inches(5.70), WHITE, SILVER, 1.2)
    add_text_box(s, Inches(0.55), Inches(1.30), Inches(5.8), Inches(0.35), "SRL — Type-1 summary (remote D5)", size=14, bold=True, color=NAVY)
    add_text_box(
        s,
        Inches(0.55),
        Inches(1.70),
        Inches(5.8),
        Inches(4.9),
        "Placeholder\n\nsr_cli show network-instance default protocols bgp routes evpn route-type 1 summary\n\nExpect: EAD from all three ESIs, aliasing tag 0.",
        size=13,
        color=MID,
    )
    add_outlined(s, Inches(6.78), Inches(1.18), Inches(6.18), Inches(5.70), WHITE, SILVER, 1.2)
    add_text_box(s, Inches(6.98), Inches(1.30), Inches(5.8), Inches(0.35), "SRL — Type-4 (same ESI only)", size=14, bold=True, color=NAVY)
    add_text_box(
        s,
        Inches(6.98),
        Inches(1.70),
        Inches(5.8),
        Inches(4.9),
        "Placeholder\n\nsr_cli show … route-type 4 summary\n\nExpect: pair-leaf ES route only. No remote-site Type-4.",
        size=13,
        color=MID,
    )

    # Placeholder: inventory
    s = new_slide(prs)
    header_bar(s, "Appendix — placeholder: CR inventory / txn log", "Fill after the next rebuild — names stay, ASNs and system IPs will not")
    add_outlined(s, Inches(0.35), Inches(1.18), Inches(12.6), Inches(5.70), WHITE, SILVER, 1.2)
    add_text_box(s, Inches(0.55), Inches(1.32), Inches(12.2), Inches(0.32), "Live values this rebuild (example only)", size=14, bold=True, color=NAVY)
    bullets(s, Inches(0.55), Inches(1.75), Inches(12.2), Inches(4.85), [
        "Namespace: clab-3-site-bl-spine",
        "Spine underlay ASN: site-1 = 101, site-2 = 104, site-3 = 106",
        "RR system IPs: spine-1 11.0.0.1 · spine-2 11.0.0.2 · spine-3 11.0.0.6 · spine-4 11.0.0.5 · spine-5 11.0.0.9 · spine-6 11.0.0.10",
        "D5 VTEPs: leaf-1 11.0.0.4 · leaf-2 11.0.0.3 · leaf-3 11.0.0.7 · leaf-4 11.0.0.8 · leaf-5 11.0.0.12 · leaf-6 11.0.0.11",
        "WAN ISLs: 12/12 Up · bgpgroup-ebgp-wan-interswitch Up · 24 RR–RR Established · vnet-l2 Up",
        "Apply txn / EQL: _______________________   (placeholder)",
        "Notes: _______________________",
    ], size=14)


def build():
    if OUT.resolve() == MASTER_PPTX.resolve():
        raise SystemExit(
            "Refusing to overwrite master docs/EDA-3-site-overlay-options-RFC.pptx "
            "(hardware diagram included). That file is hand-edited. "
            "Set EDA_PPTX_OUT to another path if you need a generated copy."
        )
    imgs = copy_assets()
    prs = open_nokia_prs()

    # 1 Title
    s = new_slide(prs, dark=True)
    add_text_box(s, Inches(0.7), Inches(1.6), Inches(12), Inches(0.5), "EVENT-DRIVEN AUTOMATION", size=14, bold=True, color=BLUE, font=FONT_TEXT)
    add_text_box(s, Inches(0.7), Inches(2.05), Inches(12), Inches(1.4), "Three-site overlay design", size=40, bold=True, color=WHITE, font=FONT_HEAD_LIGHT)
    add_text_box(s, Inches(0.7), Inches(3.45), Inches(12), Inches(0.8), "Options 1–5  ·  RFC positioning  ·  EVPN-VXLAN next-hop", size=20, color=RGBColor(0xB8, 0xC4, 0xD6), font=FONT_TEXT)
    add_text_box(s, Inches(0.7), Inches(5.15), Inches(12), Inches(0.4), "7220 IXR-D5 leaves  +  SR OS SR-1  ·  namespace clab-3-site-bl-spine", size=16, color=WHITE, font=FONT_TEXT)
    add_text_box(s, Inches(0.7), Inches(5.55), Inches(12), Inches(0.35), "Lab briefing  ·  August 2026", size=14, color=WHITE, font=FONT_TEXT)

    # 2 Agenda
    s = new_slide(prs)
    header_bar(s, "Agenda", "What we will cover")
    items = [
        ("01", "Hardware", "Site 2 right-to-left, Site 3 left-to-right, SR-1 on the WAN edge. 1/1/c3 + 1/1/c4 = intra-site SR-1 ISLs. WAN 2×2 on c5–c8."),
        ("02", "Overlay options", "Map first, then RFC, then each model. Options 1, 2 and 4: Type-5 NH stays the D5 VTEP. Option 5 DCI is the exception — SR-1s become service-aware."),
        ("03", "RFC landscape", "7348 · 7432 · 8365 · 9014 · 9469 · 7938 — what each one actually specifies"),
        ("04", "Recommendation", "Closest RFC Clos vs working eBGP overlay vs theoretical RFC 9014 stitch"),
    ]
    y = Inches(1.25)
    for num, title, blurb in items:
        add_round(s, Inches(0.5), y, Inches(0.7), Inches(0.7), BLUE)
        tb(s.shapes[-1], num, size=16, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
        add_text_box(s, Inches(1.45), y, Inches(11), Inches(0.35), title, size=20, bold=True, color=NAVY)
        add_text_box(s, Inches(1.45), y + Inches(0.32), Inches(11), Inches(0.4), blurb, size=14, color=MID)
        y += Inches(1.2)

    # 3 Hardware — Site 2 RTL / Site 3 LTR, SR-1 on WAN edge
    hardware_slide(prs)

    # 4 Options map — before RFC / per-option detail
    options_summary_slide(prs)

    # 5 Problem — wiring is the baseline, not a variant
    s = new_slide(prs)
    header_bar(s, "The design problem", "This wiring is the lab baseline. Underlay reachability was never the bug — EVPN next-hop was")
    cards = [
        (
            NAVY,
            "Lab wiring (baseline)",
            "Per site: 2× D5 + 2× SR-1. Each D5 has two links to each local SR-1 (e1-1+e1-3 → c1/c9, e1-2+e1-4 → c1/c9; second D5 uses c2/c10). "
            "Two intra-site SR-1 ISLs on 1/1/c3 and 1/1/c4. WAN is a full 2×2 on c5–c8 (12 links). "
            "Hosts: c1/c5 AllActive LACP dual-home; c3 SingleActive dual-home; c2/c4/c6 single-home. All overlay tests used this.",
        ),
        (
            BLUE,
            "What must be true",
            "Options 1, 2 and 4: Type-5 NH = originating D5 VTEP. SR-1s are not in vnet-1. VXLAN is D5 → D5. "
            "Option 2 is the same dataplane — only overlay sessions change (local RR, then RR–RR iBGP). "
            "Exception — Option 5 DCI: D5 is still the in-site VTEP. That is the only model where SR-1s become service-aware (stitch / RT / RIC). Overlay model can change; the cables do not.",
        ),
        (
            RED,
            "What broke Option 3",
            "SROS Clos spine rewrites Type-5 NH to itself on eBGP EVPN (NHS). Far leaf VXLANs to a spine that has no VNET. That is the RFC 8365 §10.2 anti-pattern.",
        ),
    ]
    x = Inches(0.4)
    for color, title, body in cards:
        add_round(s, x, Inches(1.3), Inches(4.0), Inches(5.5), PALE)
        add_rect(s, x, Inches(1.3), Inches(4.0), Inches(0.12), color)
        add_text_box(s, x + Inches(0.22), Inches(1.55), Inches(3.55), Inches(1.0), title, size=18, bold=True, color=NAVY)
        add_text_box(s, x + Inches(0.22), Inches(2.55), Inches(3.55), Inches(3.8), body, size=14, color=DARK)
        x += Inches(4.2)

    # 5 RFC landscape table
    s = new_slide(prs)
    header_bar(s, "RFC landscape", "None of these RFCs is a Clos-spine eBGP-EVPN cookbook — they split underlay, overlay, and DCI")
    rows = [
        ["RFC", "Subject", "What “align” means in this lab"],
        ["7348", "VXLAN encapsulation", "Outer UDP/IP + VNI. Flood-and-learn is the original control plane — we do not use it."],
        ["7432", "EVPN (MPLS originally)", "Originating PE is BGP next-hop. Typical overlay is iBGP + route reflector."],
        ["8365", "EVPN as VXLAN / NVO", "NVEs at the edge. ASBR next-hop-self (Option B) loses PE identity / mass-withdraw."],
        ["9014", "EVPN DC interconnect", "Join separate DCs with gateways — not by stretching one Clos or Option B ASBRs."],
        ["9469", "EVPN in Clos / NVO3", "Leaf–spine IP fabric. NVEs on leaves. Overlay independent of underlay."],
        ["7938", "eBGP underlay in one DC Clos", "One ASN for all Tier-1 spines. Unique ASN per ToR. Stops path hunting. Assumes no spine–spine."],
    ]
    table = s.shapes.add_table(len(rows), 3, Inches(0.35), Inches(1.2), Inches(12.6), Inches(5.7)).table
    table.columns[0].width = Inches(1.3)
    table.columns[1].width = Inches(3.4)
    table.columns[2].width = Inches(7.9)
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            fill_cell(table.cell(i, j), val, size=12, bold=(i == 0 or j == 0), color=WHITE if i == 0 else DARK)
    style_table(table)

    # 6-8 RFC diagrams
    picture_slide(prs, "RFC 7938 — why spines share one ASN", "Underlay loop / path-hunting control in one Clos  ·  not an EVPN next-hop rule", imgs["rfc7938"])
    picture_slide(prs, "RFC 7348 vs EVPN control plane", "Encapsulation is VXLAN  ·  this lab’s control plane is EVPN Type-2 / Type-5, not flood-and-learn", imgs["rfc7348"])
    picture_slide(prs, "RFC 8365 §10.2 — ASBR next-hop-self", "Rewriting EVPN next-hop to the spine/ASBR is the anti-pattern Option 3 hit on SROS", imgs["rfc8365"])

    # 9 RFC 9014 / 9469
    s = new_slide(prs)
    header_bar(s, "RFC 9014 and RFC 9469 — roles, not ASNs", "Three sites on this hardware is already a DCI problem as soon as WAN sits on the SR-1s")
    add_round(s, Inches(0.4), Inches(1.25), Inches(6.1), Inches(5.55), PALE)
    add_text_box(s, Inches(0.65), Inches(1.45), Inches(5.6), Inches(0.4), "RFC 9469 — Clos inside a DC", size=18, bold=True, color=NAVY)
    bullets(s, Inches(0.65), Inches(2.0), Inches(5.6), Inches(4.4), [
        "Every leaf connects to a spine layer; underlay is a routed IP fabric with ECMP.",
        "NVEs (VTEPs, VNET, ESI LAG) live on the leaves — here the D5s.",
        "Spines forward outer IP only. They should not be EVPN next-hops.",
        "Intra-site spine–spine (c3/c4) is optional; a 2×2 Clos already dual-homes both leaves.",
    ], size=14)
    add_round(s, Inches(6.8), Inches(1.25), Inches(6.1), Inches(5.55), PALE)
    add_text_box(s, Inches(7.05), Inches(1.45), Inches(5.6), Inches(0.4), "RFC 9014 — between DCs", size=18, bold=True, color=NAVY)
    bullets(s, Inches(7.05), Inches(2.0), Inches(5.6), Inches(4.4), [
        "RFC 7938 is one DC. Three locations interconnect with GWs, not a bigger Clos.",
        "Prefer service-aware GWs over RFC 8365 Option B ASBRs.",
        "If SR-1s carry WAN, those boxes are GWs/ASBRs on that face — not Clos spines.",
        "Unique ASN belongs on GWs. Shared ASN belongs on Clos Tier-1.",
    ], size=14)

    # Option 1
    picture_slide(prs, "Option 1 — one Fabric, iBGP overlay", "D5 = NVE  ·  SR-1 = Clos spine / RR  ·  shared spine ASN 101  ·  fail matrix passed (snapshot)", imgs["opt1"])
    s = new_slide(prs)
    header_bar(s, "Option 1 — how it works, pros and cons", "Closest to RFC 7432 / 8365 EVPN  ·  stretched fabric, not RFC 9014 DCI")
    add_round(s, Inches(0.4), Inches(1.2), Inches(12.5), Inches(1.55), PALE)
    bullets(s, Inches(0.55), Inches(1.3), Inches(12.2), Inches(1.4), [
        "One Fabric CR. eBGP underlay (unique D5 ASN, one ASN for all six spines). Overlay iBGP EVPN AS 65500; all six SR-1s are RRs (cluster 10.0.0.1).",
        "Type-5 next-hop stays the D5 VTEP because EVPN is iBGP from the leaf — first advertisement is already NH = VTEP. Spine–spine WAN is same-AS Internal.",
    ], size=14)
    add_round(s, Inches(0.4), Inches(2.95), Inches(6.1), Inches(3.95), PALE)
    add_rect(s, Inches(0.4), Inches(2.95), Inches(6.1), Inches(0.45), GREEN)
    add_text_box(s, Inches(0.55), Inches(3.0), Inches(5.8), Inches(0.35), "Pros", size=16, bold=True, color=WHITE)
    bullets(s, Inches(0.55), Inches(3.5), Inches(5.8), Inches(3.2), [
        "Fail matrix passed on this topology.",
        "Matches SRL-style keep-NH without SROS knobs.",
        "EDA-native: one CR, spines as RRs.",
        "RFC 7432 / 8365: PE is next-hop; NVEs on D5s.",
        "RFC 7938 underlay ASN model (shared Tier-1).",
    ], size=13)
    add_round(s, Inches(6.8), Inches(2.95), Inches(6.1), Inches(3.95), PALE)
    add_rect(s, Inches(6.8), Inches(2.95), Inches(6.1), Inches(0.45), RED)
    add_text_box(s, Inches(6.95), Inches(3.0), Inches(5.8), Inches(0.35), "Cons / RFC gaps", size=16, bold=True, color=WHITE)
    bullets(s, Inches(6.95), Inches(3.5), Inches(5.8), Inches(3.2), [
        "Does not align with RFC 9014 (one EVPN domain across three sites).",
        "Spine–spine WAN/c3/c4 breaks RFC 7938 “spines do not peer.”",
        "Every D5 peers all six RRs. Best-path may pick a remote RR (oldest / lowest peer IP, not nearest site) — same Type-5 NH (still D5 VTEP), but the installed copy can be a remote/stale view; a far RR flap still hits every leaf.",
        "Does not satisfy “eBGP overlay” if that is a hard requirement.",
    ], size=13)

    # Option 2
    picture_slide(prs, "Option 2 — three Fabrics, iBGP overlay", "Per-site Clos + local RR  ·  WAN eBGP underlay  ·  iBGP EVPN (local RR + RR–RR)  ·  L3 + L2 MH passed", imgs["opt2"])
    s = new_slide(prs)
    header_bar(s, "Option 2 — how it works, pros and cons", "Best RFC Clos + interconnect fit on this hardware  ·  L2 AllActive MH proven 2026-08-27")
    add_round(s, Inches(0.4), Inches(1.2), Inches(12.5), Inches(1.55), PALE)
    bullets(s, Inches(0.55), Inches(1.3), Inches(12.2), Inches(1.4), [
        "Three Fabric CRs (no 4th WAN Fabric). D5s peer only the local spine pair. Per-site spine ASN from live Fabric.status (asn-pool reallocates). WAN ISLs are standalone eBGP (no EVPN).",
        "RR–RR iBGP EVPN (omit nextHopSelf — SROS BGP #12). Type-5 NH = D5 VTEP. Stretched L2 vnet-l2 + AllActive ESI: remote D5s use Type-1 from all three ESIs; Type-4 is same-ESI only.",
    ], size=13)
    add_round(s, Inches(0.4), Inches(2.95), Inches(6.1), Inches(3.95), PALE)
    add_rect(s, Inches(0.4), Inches(2.95), Inches(6.1), Inches(0.45), GREEN)
    add_text_box(s, Inches(0.55), Inches(3.0), Inches(5.8), Inches(0.35), "Pros", size=16, bold=True, color=WHITE)
    bullets(s, Inches(0.55), Inches(3.5), Inches(5.8), Inches(3.2), [
        "L3 fail matrix passed (2026-08-26). L2 AllActive MH fail matrix passed (2026-08-27).",
        "RFC 9469: real per-site Clos; WAN is interconnect.",
        "RFC 7432 / 8365: iBGP EVPN, NH = VTEP. Type-1 used at remote sites.",
        "Failure domain: kill a remote spine, local leaves have no session to lose.",
        "RFC 7938-like inside each pod (shared site spine ASN).",
    ], size=13)
    add_round(s, Inches(6.8), Inches(2.95), Inches(6.1), Inches(3.95), PALE)
    add_rect(s, Inches(6.8), Inches(2.95), Inches(6.1), Inches(0.45), RED)
    add_text_box(s, Inches(6.95), Inches(3.0), Inches(5.8), Inches(0.35), "Cons / RFC gaps", size=16, bold=True, color=WHITE)
    bullets(s, Inches(6.95), Inches(3.5), Inches(5.8), Inches(3.2), [
        "More YAML: 3 Fabrics + WAN ISLs + RR–RR peers + LAG + vnet-l2 (appendix).",
        "RFC 9014 Partial — interconnect is RR–RR, not tenant GWs.",
        "Still iBGP overlay (not eBGP-OL).",
        "Intra-site spine pair still Internal (shared site ASN).",
    ], size=13)

    # Option 3
    picture_slide(prs, "Option 3 — eBGP overlay on Clos spines", "Shared ASN 101  ·  SROS as spine  ·  Type-5 NH rewritten  ·  fail matrix did not pass", imgs["opt3"])
    s = new_slide(prs)
    header_bar(s, "Option 3 — how it works, pros and cons", "This is the RFC misaligned design  ·  Configlets did not keep the VTEP")
    add_round(s, Inches(0.4), Inches(1.2), Inches(12.5), Inches(1.7), PALE)
    bullets(s, Inches(0.55), Inches(1.3), Inches(12.2), Inches(1.55), [
        "One Fabric, overlayProtocol EBGP. EVPN rides the same unnumbered ISL sessions as IPv4/IPv6. Spine–spine remains Internal (ASN 101).",
        "SRL D5 originates Type-5 with NH = VTEP. SROS spine NHS on eBGP EVPN. Far leaf installs spine IP. Spines are not in vnet-1 → cross-site FAIL.",
        "On-box: inter-as-vpn, rr-vpn-forwarding, def-recv-evpn-encap vxlan, next-hop-unchanged + third-party-nexthop — NH stayed the spine.",
    ], size=13)
    add_round(s, Inches(0.4), Inches(3.1), Inches(6.1), Inches(3.8), PALE)
    add_rect(s, Inches(0.4), Inches(3.1), Inches(6.1), Inches(0.45), GREEN)
    add_text_box(s, Inches(0.55), Inches(3.15), Inches(5.8), Inches(0.35), "Pros (theoretical)", size=16, bold=True, color=WHITE)
    bullets(s, Inches(0.55), Inches(3.65), Inches(5.8), Inches(3.0), [
        "Single Fabric, eBGP UL and OL — simple CR.",
        "RFC 7938 underlay ASN still shared.",
        "Would match SRL spines if SROS omitted EVPN NHS.",
    ], size=13)
    add_round(s, Inches(6.8), Inches(3.1), Inches(6.1), Inches(3.8), PALE)
    add_rect(s, Inches(6.8), Inches(3.1), Inches(6.1), Inches(0.45), RED)
    add_text_box(s, Inches(6.95), Inches(3.15), Inches(5.8), Inches(0.35), "Cons / RFC — does not align", size=16, bold=True, color=WHITE)
    bullets(s, Inches(6.95), Inches(3.65), Inches(5.8), Inches(3.0), [
        "RFC 7432 No: NH is not the PE.",
        "RFC 8365 §10.2 No: Option B ASBR NHS.",
        "RFC 9469 No: spine is an overlay next-hop.",
        "RFC 9014 No: not GW interconnect.",
        "Lab: F0 cross-site FAIL. Do not retry those Configlets.",
    ], size=13)

    # Option 4
    picture_slide(prs, "Option 4 — SROS as borderleaf / GW · eBGP overlay (live)", "D5 = leaf  ·  SR-1 = unique-ASN borderleaf  ·  eBGP underlay + eBGP overlay  ·  L3 fail matrix passed", imgs["opt4"])
    s = new_slide(prs)
    header_bar(s, "Option 4 — how it works, pros and cons", "RFC 9014 / 8365 GW pattern  ·  not RFC 7938 Clos spine  ·  live on Talos")
    add_round(s, Inches(0.4), Inches(1.2), Inches(12.5), Inches(1.55), PALE)
    bullets(s, Inches(0.55), Inches(1.3), Inches(12.2), Inches(1.4), [
        "No spines: selector. D5 role=leaf, SR-1 role=wan as Fabric borderleafs. Unique ASN per SR-1. wanEdge + wanCore ISLs. Overlay is eBGP EVPN, no RR.",
        "Type-5 NH = D5 VTEP. SROS uses inter-as-vpn as VXLAN ASBR because the node is a unique-ASN overlay PE — not because NHS was turned off like SRL.",
    ], size=14)
    add_round(s, Inches(0.4), Inches(2.95), Inches(6.1), Inches(3.95), PALE)
    add_rect(s, Inches(0.4), Inches(2.95), Inches(6.1), Inches(0.45), GREEN)
    add_text_box(s, Inches(0.55), Inches(3.0), Inches(5.8), Inches(0.35), "Pros", size=16, bold=True, color=WHITE)
    bullets(s, Inches(0.55), Inches(3.5), Inches(5.8), Inches(3.2), [
        "Live. L3 fail matrix passed (Type-5 NH = D5 VTEP).",
        "eBGP overlay without Configlet.",
        "L3 dataplane matches Option 1/2.",
        "RFC 9014 Partial: GW/ASBR numbering and role.",
        "No SROS keep-NH leaf required.",
    ], size=13)
    add_round(s, Inches(6.8), Inches(2.95), Inches(6.1), Inches(3.95), PALE)
    add_rect(s, Inches(6.8), Inches(2.95), Inches(6.1), Inches(0.45), RED)
    add_text_box(s, Inches(6.95), Inches(3.0), Inches(5.8), Inches(0.35), "Cons / RFC gaps", size=16, bold=True, color=WHITE)
    bullets(s, Inches(6.95), Inches(3.5), Inches(5.8), Inches(3.2), [
        "SROS eBGP does not carry EVPN Type-1/4 — stretched L2 + ESI MH can fail. Use Option 1/2 iBGP RR for L2.",
        "RFC 7938 No: no shared Tier-1 ASN (weaker path-hunting control).",
        "RFC 9469 Partial: no Clos spine tier; leaf–BL not leaf–spine.",
        "RFC 7432 Partial: no RR; eBGP overlay not iBGP+RR.",
        "GWs are also the WAN core — not dedicated DCI GWs.",
    ], size=13)

    option5_slides(prs)

    # Comparison
    s = new_slide(prs)
    header_bar(s, "Options at a glance", "Same cables for every option  ·  do not mix models")
    rows = [
        ["", "Opt 1", "Opt 2", "Opt 3", "Opt 4 live", "Opt 5 theory"],
        ["EDA roles", "D5 BL · SR-1 spine", "Per-site same", "D5 BL · SR-1 spine", "D5 leaf · SR-1 BL/wan", "D5 NVE · SR-1 DCI/BL"],
        ["Underlay", "eBGP, spine ASN 101", "eBGP, ASN per site", "eBGP, spine ASN 101", "eBGP, unique per SR-1", "eBGP WAN; per-site fabric"],
        ["Overlay", "iBGP EVPN + RR", "iBGP: local RR + RR–RR", "eBGP EVPN on ISLs", "eBGP EVPN, no RR", "iBGP in-site; stitch at GW"],
        ["Type-5 NH", "D5 VTEP", "D5 VTEP", "Spine (FAIL)", "D5 VTEP", "D5 VTEP (in-site)"],
        ["Fail matrix", "Passed", "L3 + L2 passed", "Did not pass", "L3 passed", "Not tested"],
        ["Configlet", "No", "No", "Tried — no effect", "No", "—"],
    ]
    table = s.shapes.add_table(len(rows), 6, Inches(0.18), Inches(1.2), Inches(12.98), Inches(5.7)).table
    widths = [1.45, 2.25, 2.35, 2.25, 2.35, 2.33]
    for i, w in enumerate(widths):
        table.columns[i].width = Inches(w)
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            col = WHITE if i == 0 else DARK
            if i and j == 3 and "FAIL" in val:
                col = RED
            fill_cell(table.cell(i, j), val, size=10, bold=(i == 0 or j == 0), color=col if i else WHITE, align=PP_ALIGN.CENTER if j else PP_ALIGN.LEFT)
    style_table(table)

    # RFC matrix
    s = new_slide(prs)
    header_bar(s, "RFC alignment matrix", "Align = matches the RFC model  ·  Partial = same idea, topology/role differs  ·  No = contradicts")
    rows = [
        ["RFC", "Opt 1", "Opt 2", "Opt 3", "Opt 4", "Opt 5 theory"],
        ["7348 encap", "Partial — EVPN CP", "Partial — EVPN CP", "Partial — EVPN CP", "Partial — EVPN CP", "Partial — EVPN CP"],
        ["7432 EVPN NH / RR", "Align", "Align", "No — NH = spine", "Partial — NH ok, no RR", "Align — PE NH in-site"],
        ["8365 NVE / no NHS", "Align", "Align", "No — §10.2 ASBR", "Partial — GW keep-NH", "Align — NVE edge, GW stitch"],
        ["9014 DC GW", "No — stretched fabric", "Partial — RR–RR not GW", "No — Option B transit", "Partial — GW as WAN core", "Align — dedicated DCI GW"],
        ["9469 Clos", "Partial — WAN on spines", "Align (best Clos)", "No — spine is overlay NH", "Partial — no spine tier", "Partial — leaf–BL + DCI"],
        ["7938 shared spine ASN", "Partial — ASN yes; spines peer", "Partial — per-site ASN", "Partial — underlay ASN only", "No — unique ASN / no Tier-1", "No at GW; N/A for DCI"],
    ]
    table = s.shapes.add_table(len(rows), 6, Inches(0.16), Inches(1.18), Inches(13.0), Inches(5.75)).table
    for i, w in enumerate([1.55, 2.25, 2.25, 2.25, 2.35, 2.35]):
        table.columns[i].width = Inches(w)
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            color = DARK
            if i and "No" in val.split("—")[0].strip()[:4]:
                color = RED
            elif i and val.startswith("Align"):
                color = GREEN
            fill_cell(table.cell(i, j), val, size=9, bold=(i == 0 or j == 0), color=WHITE if i == 0 else color, align=PP_ALIGN.LEFT)
    style_table(table)

    # Recommendation
    s = new_slide(prs)
    header_bar(s, "Recommendation on this hardware", "RFC Clos, working eBGP overlay, and RFC 9014 stitch are different patterns")
    recs = [
        (BLUE, "Closest RFC Clos (lab)", "Option 2 (or Option 1 if one EVPN domain is acceptable). D5 = leaf/NVE, SR-1 = shared-ASN spine/RR inside the site, WAN as interconnect with iBGP EVPN RR–RR. L2 AllActive MH + Type-1/4 validated 2026-08-27. Matches 7432, 8365, 9469; 9014 only Partial."),
        (GREEN, "Working eBGP overlay (live)", "Option 4. SR-1s are borderleaf/GWs with unique ASN and eBGP overlay. L3 Type-5 works; SROS eBGP does not carry Type-1/4 so stretched L2 + ESI MH can fail. RFC 9014/8365 GW numbering, not RFC 7938. Use for L3 when iBGP overlay is not allowed; L2 MH needs Option 1/2."),
        (AMBER, "Closest RFC interconnect (theoretical)", "Option 5. Same cables; SR-1s are DCI GWs that stitch per-site EVPN domains (RIC / RT / 9014 GW). Aligns 9014, 7432, 8365 better than stretching Clos or using the GW as WAN core. Not lab-tested."),
        (RED, "Do not use", "Option 3. Clos spine + eBGP EVPN + SROS NHS. RFC 8365 §10.2 anti-pattern. Configlets cannot create SRL-style keep-NH on 26.3.R1 with a shared spine ASN."),
    ]
    y = Inches(1.18)
    for color, title, body in recs:
        add_round(s, Inches(0.45), y, Inches(12.4), Inches(1.38), PALE)
        add_rect(s, Inches(0.45), y, Inches(0.12), Inches(1.38), color)
        add_text_box(s, Inches(0.8), y + Inches(0.08), Inches(11.8), Inches(0.32), title, size=16, bold=True, color=NAVY)
        add_text_box(s, Inches(0.8), y + Inches(0.40), Inches(11.8), Inches(0.88), body, size=13, color=DARK)
        y += Inches(1.48)

    # Closing
    s = new_slide(prs, dark=True)
    add_rect(s, 0, 0, Inches(0.18), SLIDE_H, BLUE)
    add_text_box(s, Inches(0.8), Inches(2.0), Inches(11.5), Inches(0.7), "Summary", size=18, bold=True, color=BLUE, font=FONT_TEXT)
    add_text_box(s, Inches(0.8), Inches(2.7), Inches(11.5), Inches(2.5), "Same cables. Five control-plane models — Option 5 is theoretical.\nOnly Option 3 fails the dataplane — SROS Clos spines rewrite EVPN next-hop.\nRFC 7938 explains shared spine ASN. It does not give SROS SRL-style keep-NH.\nRFC 9014 is Option 5 stitch, not stretching one Clos over the WAN.", size=20, color=WHITE, font=FONT_HEAD_LIGHT)
    add_text_box(s, Inches(0.8), Inches(5.5), Inches(11.5), Inches(0.8), "Detail: docs/3-site-bl-spine-fabric-and-failure.md  ·  § RFC alignment", size=14, color=RGBColor(0xB8, 0xC4, 0xD6), font=FONT_TEXT)

    appendix_option2_l2(prs)

    prs.save(str(OUT))
    n = sanitize_pptx(OUT)
    print(f"Wrote {OUT}" + (f" (sanitized {n} float EMUs)" if n else ""))


if __name__ == "__main__":
    build()
