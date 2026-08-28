#!/usr/bin/env python3
"""Master-PPTX: append Option 4 T4/ASBR appendix + replace option PNGs
with native ungrouped shapes and real client cabling.

Does not rewrite existing slide text (titles/subtitles stay). Does not
group diagram shapes. Does not write via build-options-pptx.py.
"""
from __future__ import annotations

import copy
import datetime as dt
import io
import re
import shutil
import zipfile
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Inches, Pt

REPO = Path(__file__).resolve().parents[1]
MASTER = REPO / "docs" / "EDA-3-site-overlay-options-RFC.pptx"

NAVY = RGBColor(0x00, 0x11, 0x35)
BLUE = RGBColor(0x00, 0x5A, 0xFF)
TEAL = RGBColor(0x0D, 0x73, 0x7A)
GREEN = RGBColor(0x0B, 0x7A, 0x3B)
ORANGE = RGBColor(0xE0, 0x7A, 0x00)
RED = RGBColor(0xC0, 0x39, 0x2B)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
DARK = RGBColor(0x33, 0x33, 0x33)
MID = RGBColor(0x5C, 0x67, 0x70)
PALE = RGBColor(0xF4, 0xF6, 0xF8)
SILVER = RGBColor(0xC8, 0xCE, 0xD4)
SITE_BG = RGBColor(0xEE, 0xF1, 0xF5)
SPINE_FILL = RGBColor(0x00, 0x3A, 0x7A)
LEAF_FILL = RGBColor(0x1A, 0x8A, 0x8A)
HOST_FILL = RGBColor(0xE8, 0xEE, 0xF4)
FONT = "Nokia Pure Text"

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)
NS_P = "http://schemas.openxmlformats.org/presentationml/2006/main"
NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
IMG_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image"

# Same bounding box as the current option PNGs (do not move titles).
PIC_L, PIC_T = Inches(0.280), Inches(1.120)
PIC_W, PIC_H = Inches(12.180), Inches(5.780)

T4_TEXTS = [
    "Appendix — Option 4: why local Type-4 is missing",
    "eBGP ASBR  ·  ES-import RT  ·  2026-08-28  ·  same SR-1s reflected T4 as Option 2 RRs",
    "Topic",
    "What happens",
    "What we saw",
    "D5s originate Type-4",
    "Yes — both local PEs send ES routes.",
    "SROS BL RIB has both: spine-1 ESI-02 from 11.0.0.1 and 11.0.0.6; spine-3 ESI-03 from 11.0.0.3 and 11.0.0.4.",
    "D5 Type-4 table",
    "Empty — ASBR does not re-advertise ES-import RT.",
    "SROS eBGP ASBR does not send Type-4 to other EVPN neighbors (local pair or WAN).",
    "Type-1 (EVI RT)",
    "Yes — remotes install T1 for all three ESIs.",
    "inter-as-vpn re-advertises EVI-RT routes (T1/T2/T3). Aliasing works; DF does not.",
    "Same boxes as Option 2 RRs",
    "They did reflect Type-4 then.",
    "Cause is role (eBGP ASBR vs iBGP RR) plus ES-import RT — not “SROS cannot do Type-4.”",
    (
        "•  D5s originate Type-4. SROS borderleafs have both local PEs in RIB. "
        "They do not re-advertise the ES-import RT on eBGP."
    ),
    (
        "•  Type-1 works because it uses the EVI RT, which inter-as-vpn does "
        "re-advertise. Local DF still needs Type-4 between the pair."
    ),
    (
        "•  Same SR-1s reflected Type-4 as Option 2 iBGP RRs. Not a platform "
        "gap — ASBR vs RR."
    ),
]


def _emu(v) -> int:
    if isinstance(v, Emu) or hasattr(v, "emu"):
        return int(v)
    return int(round(float(v)))


def _inch(v) -> float:
    if hasattr(v, "emu"):
        return v.emu / 914400.0
    return float(v)


class Box:
    def __init__(self, l, t, w, h, name=""):
        self.l, self.t, self.w, self.h = l, t, w, h
        self.name = name

    @property
    def cx(self):
        return self.l + self.w // 2

    @property
    def cy(self):
        return self.t + self.h // 2

    @property
    def r(self):
        return self.l + self.w

    @property
    def bot(self):
        return self.t + self.h


def _set_run(run, text, size=11, bold=False, color=DARK, font=FONT):
    run.text = text
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    run.font.name = font


def add_round(slide, box: Box, fill, line=NAVY, line_pt=1.0):
    sh = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, _emu(box.l), _emu(box.t), _emu(box.w), _emu(box.h)
    )
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    sh.line.color.rgb = line
    sh.line.width = Pt(line_pt)
    if box.name:
        sh.name = box.name
    return sh


def add_tb(slide, l, t, w, h, text, size=11, bold=False, color=DARK, name=""):
    box = slide.shapes.add_textbox(_emu(l), _emu(t), _emu(w), _emu(h))
    if name:
        box.name = name
    tf = box.text_frame
    tf.word_wrap = True
    tf.auto_size = None
    try:
        tf._txBody.bodyPr.set("anchor", "ctr")
    except Exception:
        pass
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    _set_run(r, text, size=size, bold=bold, color=color)
    return box


def add_line(slide, x1, y1, x2, y2, color, width_pt=1.6, dash=False, name=""):
    c = slide.shapes.add_connector(
        MSO_CONNECTOR.STRAIGHT, _emu(x1), _emu(y1), _emu(x2), _emu(y2)
    )
    c.line.color.rgb = color
    c.line.width = Pt(width_pt)
    if dash:
        c.line.dash_style = MSO_LINE.DASH
    if name:
        c.name = name
    return c


def labelled_box(slide, box: Box, title, sub, fill, title_color=WHITE, sub_color=None):
    add_round(slide, box, fill, NAVY, 1.05)
    if sub:
        add_tb(slide, box.l, box.t + Inches(0.02), box.w, Inches(0.20), title, 9, True, title_color, box.name + "-t")
        add_tb(
            slide,
            box.l,
            box.t + Inches(0.20),
            box.w,
            Inches(0.18),
            sub,
            8,
            False,
            sub_color or RGBColor(0xD0, 0xE4, 0xFF),
            box.name + "-s",
        )
    else:
        add_tb(slide, box.l, box.t, box.w, box.h, title, 10, True, title_color, box.name + "-t")


def site_geometry(i: int):
    margin = Inches(0.06)
    gap = Inches(0.10)
    sw = Emu((_emu(PIC_W) - 2 * _emu(margin) - 2 * _emu(gap)) // 3)
    sx = Emu(_emu(PIC_L) + _emu(margin) + i * (_emu(sw) + _emu(gap)))
    sy = Emu(_emu(PIC_T) + _emu(Inches(0.02)))
    sh = Emu(_emu(PIC_H) - _emu(Inches(0.48)))
    site = Box(sx, sy, sw, sh, f"site-{i+1}-bg")
    dw, dh = Inches(1.18), Inches(0.40)
    pad = Inches(0.20)
    s1 = Box(sx + pad, sy + Inches(0.38), dw, dh, f"spine-{i*2+1}")
    s2 = Box(sx + sw - pad - dw, sy + Inches(0.38), dw, dh, f"spine-{i*2+2}")
    l1 = Box(sx + pad, sy + Inches(1.52), dw, dh, f"leaf-{i*2+1}")
    l2 = Box(sx + sw - pad - dw, sy + Inches(1.52), dw, dh, f"leaf-{i*2+2}")
    return site, (s1, s2), (l1, l2)


def client_boxes(leaves, site_i: int):
    l1, l2 = leaves
    cw, ch = Inches(0.92), Inches(0.36)
    mid = (l1.cx + l2.cx) // 2
    y = l1.bot + Inches(0.28)
    mh = Box(mid - cw - Inches(0.06), y, cw, ch, f"c{site_i*2+1}")
    sh = Box(mid + Inches(0.06), y, cw, ch, f"c{site_i*2+2}")
    return mh, sh


def draw_clients(slide, leaves, site_i: int):
    l1, l2 = leaves
    mh, sh = client_boxes(leaves, site_i)
    add_line(slide, l1.cx - Inches(0.10), l1.bot, mh.cx - Inches(0.12), mh.t, DARK, 1.7, name=f"acc-l{site_i*2+1}-c{site_i*2+1}")
    add_line(slide, l2.cx - Inches(0.16), l2.bot, mh.cx + Inches(0.12), mh.t, DARK, 1.7, name=f"acc-l{site_i*2+2}-c{site_i*2+1}")
    add_line(slide, l2.cx + Inches(0.10), l2.bot, sh.cx, sh.t, MID, 1.7, name=f"acc-l{site_i*2+2}-c{site_i*2+2}")
    labelled_box(slide, mh, f"c{site_i*2+1} A/A", "e1-5 + e1-6", HOST_FILL, NAVY, MID)
    labelled_box(slide, sh, f"c{site_i*2+2} SH", "e1-5", HOST_FILL, NAVY, MID)


def local_underlay(slide, spines, leaves, color=TEAL, width=1.8, ox=0):
    for li, lf in enumerate(leaves):
        for si, sp in enumerate(spines):
            add_line(
                slide,
                lf.cx + Inches(ox),
                lf.t,
                sp.cx + Inches(ox),
                sp.bot,
                color,
                width,
                name=f"ul-l{li}-s{si}",
            )


def local_overlay_dash(slide, spines, leaves, color=GREEN, ox=0.10):
    for li, lf in enumerate(leaves):
        for si, sp in enumerate(spines):
            add_line(
                slide,
                lf.cx + Inches(ox),
                lf.t,
                sp.cx + Inches(ox),
                sp.bot,
                color,
                1.45,
                dash=True,
                name=f"ol-l{li}-s{si}",
            )


def parallel_ul_ol(slide, spines, leaves):
    local_underlay(slide, spines, leaves, TEAL, 1.8, ox=-0.10)
    for li, lf in enumerate(leaves):
        for si, sp in enumerate(spines):
            add_line(
                slide,
                lf.cx + Inches(0.10),
                lf.t,
                sp.cx + Inches(0.10),
                sp.bot,
                ORANGE,
                1.6,
                name=f"ol-l{li}-s{si}",
            )


def intra_spine(slide, spines, color=NAVY, width=1.8, name="c3c4"):
    a, b = spines
    add_line(slide, a.r, a.cy, b.l, b.cy, color, width, name=name)


def wan_2x2(slide, site_spines, color, width=1.5, dash=False, y_base_off=0.0, prefix="wan"):
    """Horizontal 2×2 at the spine row — never through the leaf row."""
    n = 0
    for i in range(len(site_spines) - 1):
        a_pair, b_pair = site_spines[i], site_spines[i + 1]
        for ai, a in enumerate(a_pair):
            for bi, b in enumerate(b_pair):
                off = Inches(y_base_off + (n % 4 - 1.5) * 0.055)
                add_line(
                    slide,
                    a.r,
                    a.cy + off,
                    b.l,
                    b.cy + off,
                    color,
                    width,
                    dash=dash,
                    name=f"{prefix}-{i}-{ai}{bi}",
                )
                n += 1


def legend(slide, items):
    y = PIC_T + PIC_H - Inches(0.38)
    x = PIC_L + Inches(0.10)
    for color, dashed, label in items:
        add_line(slide, x, y + Inches(0.10), x + Inches(0.38), y + Inches(0.10), color, 2.2, dash=dashed)
        add_tb(slide, x + Inches(0.42), y, Inches(2.55), Inches(0.22), label, 8, False, DARK)
        x += Inches(3.05)


def site_label(slide, site: Box, title, sub=""):
    add_tb(slide, site.l, site.t + Inches(0.02), site.w, Inches(0.20), title, 12, True, NAVY, site.name + "-title")
    if sub:
        add_tb(slide, site.l, site.t + Inches(0.20), site.w, Inches(0.16), sub, 8, False, MID, site.name + "-sub")


def draw_opt1(slide):
    site_spines = []
    laid = []
    asns = [("SITE 1", "spine ASN 101", "AS 65101"), ("SITE 2", "spine ASN 101", "AS 65201"), ("SITE 3", "spine ASN 101", "AS 65301")]
    for i, (name, sasn, lasn) in enumerate(asns):
        site, spines, leaves = site_geometry(i)
        add_round(slide, site, SITE_BG, SILVER, 1.0)
        site_label(slide, site, name, sasn)
        site_spines.append(spines)
        laid.append((spines, leaves, lasn, i))
        local_underlay(slide, spines, leaves)
        intra_spine(slide, spines)
        local_overlay_dash(slide, spines, leaves)
    # Remote iBGP to other RRs: spine-row dashes (not leaf–leaf cables).
    wan_2x2(slide, site_spines, GREEN, 1.2, dash=True, y_base_off=-0.22, prefix="ibgp-remote")
    wan_2x2(slide, site_spines, NAVY, 1.5, dash=False, y_base_off=0.12, prefix="wan")
    for spines, leaves, lasn, i in laid:
        for sp, lab in zip(spines, (f"spine-{i*2+1}", f"spine-{i*2+2}")):
            labelled_box(slide, sp, lab, "RR", SPINE_FILL)
        for lf, lab in zip(leaves, (f"leaf-{i*2+1}", f"leaf-{i*2+2}")):
            labelled_box(slide, lf, lab, lasn, LEAF_FILL)
        draw_clients(slide, leaves, i)
    legend(
        slide,
        [
            (TEAL, False, "Underlay eBGP (leaf–spine, local)"),
            (GREEN, True, "iBGP EVPN (local + remote RRs)"),
            (NAVY, False, "Internal / WAN 2×2 (spine row)"),
            (DARK, False, "Clients: odd A/A, even SH"),
        ],
    )


def draw_opt2(slide):
    site_spines = []
    labels = [
        ("SITE 1 ASN 105", "local RR", "65101"),
        ("SITE 2 ASN 101", "local RR", "65201"),
        ("SITE 3 ASN 103", "local RR", "65301"),
    ]
    laid = []
    for i, (name, _, lasn) in enumerate(labels):
        site, spines, leaves = site_geometry(i)
        add_round(slide, site, SITE_BG, SILVER, 1.0)
        site_label(slide, site, name)
        site_spines.append(spines)
        laid.append((spines, leaves, lasn, i))
        local_underlay(slide, spines, leaves)
        local_overlay_dash(slide, spines, leaves)
        intra_spine(slide, spines)
    wan_2x2(slide, site_spines, ORANGE, 1.6, dash=False, y_base_off=0.10, prefix="wan-ebgp")
    wan_2x2(slide, site_spines, ORANGE, 1.3, dash=True, y_base_off=-0.22, prefix="rr-rr")
    for spines, leaves, lasn, i in laid:
        for sp, lab in zip(spines, (f"spine-{i*2+1}", f"spine-{i*2+2}")):
            labelled_box(slide, sp, lab, "local RR", SPINE_FILL)
        for lf, lab in zip(leaves, (f"leaf-{i*2+1}", f"leaf-{i*2+2}")):
            labelled_box(slide, lf, lab, f"AS {lasn}", LEAF_FILL)
        draw_clients(slide, leaves, i)
    legend(
        slide,
        [
            (TEAL, False, "underlay eBGP leaf–spine LOCAL"),
            (GREEN, True, "iBGP EVPN local RR only"),
            (ORANGE, False, "WAN eBGP 2×2 (spine row)"),
            (ORANGE, True, "RR–RR iBGP EVPN (spine row)"),
        ],
    )


def draw_opt3(slide):
    site_spines = []
    laid = []
    for i, name in enumerate(("SITE 1", "SITE 2", "SITE 3")):
        site, spines, leaves = site_geometry(i)
        add_round(slide, site, SITE_BG, SILVER, 1.0)
        site_label(slide, site, name, "Spine ASN (shared) 101")
        site_spines.append(spines)
        laid.append((spines, leaves, i))
        parallel_ul_ol(slide, spines, leaves)
        intra_spine(slide, spines)
    wan_2x2(slide, site_spines, NAVY, 1.7, dash=False, y_base_off=0.10, prefix="wan-int")
    wan_2x2(slide, site_spines, ORANGE, 1.4, dash=False, y_base_off=-0.20, prefix="wan-ol")
    for spines, leaves, i in laid:
        for sp, lab in zip(spines, (f"spine-{i*2+1}", f"spine-{i*2+2}")):
            labelled_box(slide, sp, lab, "NHS", SPINE_FILL)
        for lf, lab in zip(leaves, (f"leaf-{i*2+1}", f"leaf-{i*2+2}")):
            labelled_box(slide, lf, lab, "D5", LEAF_FILL)
        draw_clients(slide, leaves, i)
    # Failure marker near site-3 — new diagram ink, not a title edit.
    _site3, _sp3, lf3 = site_geometry(2)
    x = lf3[0].r + Inches(0.04)
    y = lf3[0].t
    mark = Box(x, y, Inches(0.28), Inches(0.28), "fail-x")
    sh = slide.shapes.add_shape(MSO_SHAPE.OVAL, _emu(mark.l), _emu(mark.t), _emu(mark.w), _emu(mark.h))
    sh.fill.solid()
    sh.fill.fore_color.rgb = RED
    sh.line.fill.background()
    sh.name = "fail-x"
    add_tb(slide, mark.l, mark.t, mark.w, mark.h, "X", 12, True, WHITE, "fail-x-t")
    legend(
        slide,
        [
            (TEAL, False, "Underlay eBGP"),
            (NAVY, False, "Spine–spine WAN Internal"),
            (ORANGE, False, "Overlay eBGP EVPN (same ISLs)"),
            (RED, False, "FAIL — SROS spine NHS"),
        ],
    )


def draw_opt4(slide):
    site_gws = []
    labels = [
        ("SITE 1", ("AS 101", "AS 102"), ("AS 100", "AS 103")),
        ("SITE 2", ("AS 105", "AS 106"), ("AS 104", "AS 107")),
        ("SITE 3", ("AS 109", "AS 110"), ("AS 108", "AS 111")),
    ]
    laid = []
    for i, (name, gwas, las) in enumerate(labels):
        site, gws, leaves = site_geometry(i)
        add_round(slide, site, SITE_BG, SILVER, 1.0)
        site_label(slide, site, name)
        site_gws.append(gws)
        laid.append((gws, leaves, gwas, las, i))
        parallel_ul_ol(slide, gws, leaves)
        intra_spine(slide, gws, ORANGE, 1.8, name=f"wancore-intra-{i}")
    wan_2x2(slide, site_gws, ORANGE, 1.6, dash=False, y_base_off=0.10, prefix="wancore")
    wan_2x2(slide, site_gws, ORANGE, 1.3, dash=True, y_base_off=-0.22, prefix="wancore-ol")
    for gws, leaves, gwas, las, i in laid:
        for gw, lab in zip(gws, gwas):
            labelled_box(slide, gw, "SR-1", lab, SPINE_FILL)
        for lf, lab in zip(leaves, las):
            labelled_box(slide, lf, "D5 leaf", lab, LEAF_FILL)
        draw_clients(slide, leaves, i)
    legend(
        slide,
        [
            (TEAL, False, "wanEdge eBGP (underlay)"),
            (ORANGE, False, "wanEdge OL + wanCore eBGP"),
            (ORANGE, True, "overlay eBGP on wanCore"),
            (DARK, False, "Clients: odd A/A, even SH"),
        ],
    )


def _blank_slide():
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H
    layout = prs.slide_layouts[6] if len(prs.slide_layouts) > 6 else prs.slide_layouts[0]
    slide = prs.slides.add_slide(layout)
    for sh in list(slide.shapes):
        el = sh._element
        parent = el.getparent()
        if parent is not None:
            parent.remove(el)
    return prs, slide


def shape_elements(draw_fn) -> list[etree._Element]:
    prs, slide = _blank_slide()
    draw_fn(slide)
    buf = io.BytesIO()
    prs.save(buf)
    with zipfile.ZipFile(io.BytesIO(buf.getvalue())) as z:
        xml = z.read("ppt/slides/slide1.xml")
    root = etree.fromstring(xml)
    sp_tree = root.find(f"{{{NS_P}}}cSld/{{{NS_P}}}spTree")
    if sp_tree is None:
        sp_tree = root.find(f".//{{{NS_P}}}spTree")
    kids = []
    for child in list(sp_tree):
        tag = child.tag.split("}")[-1]
        if tag in ("nvGrpSpPr", "grpSpPr"):
            continue
        if tag == "grpSp":
            raise RuntimeError("diagram created a group — abort (must stay ungrouped)")
        kids.append(copy.deepcopy(child))
    if len(kids) < 20:
        raise RuntimeError(f"too few diagram shapes: {len(kids)}")
    return kids


def _cNvPr(el):
    return el.findall(f".//{{{NS_A}}}cNvPr")


def inject_shapes(slide_xml: bytes, new_kids: list[etree._Element]) -> bytes:
    root = etree.fromstring(slide_xml)
    sp_tree = root.find(f".//{{{NS_P}}}spTree")
    # Drop pictures only. Keep title/subtitle text boxes.
    for pic in list(sp_tree.findall(f"{{{NS_P}}}pic")):
        sp_tree.remove(pic)
    ids = []
    for pr in sp_tree.findall(f".//{{{NS_A}}}cNvPr"):
        try:
            ids.append(int(pr.get("id", "0")))
        except ValueError:
            pass
    next_id = max(ids, default=10) + 1
    for kid in new_kids:
        for pr in _cNvPr(kid):
            pr.set("id", str(next_id))
            next_id += 1
        sp_tree.append(kid)
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def strip_image_rels(rels_xml: bytes) -> bytes:
    root = etree.fromstring(rels_xml)
    for rel in list(root):
        if rel.get("Type") == IMG_REL:
            root.remove(rel)
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def replace_texts(xml: str, texts: list[str]) -> str:
    found = re.findall(r"<a:t>[^<]*</a:t>", xml)
    if len(found) != len(texts):
        raise RuntimeError(f"text runs {len(found)} != {len(texts)}")
    it = iter(texts)

    def repl(_m: re.Match[str]) -> str:
        t = next(it)
        t = t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        return f"<a:t>{t}</a:t>"

    out = re.sub(r"<a:t>[^<]*</a:t>", repl, xml)
    try:
        next(it)
        raise RuntimeError("unused texts")
    except StopIteration:
        pass
    return out


def main() -> None:
    if not MASTER.exists():
        raise SystemExit(f"missing {MASTER}")
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    bak = MASTER.with_name(f"{MASTER.name}.bak-t4-native-{stamp}")
    shutil.copy2(MASTER, bak)

    elements = {
        11: shape_elements(draw_opt1),
        13: shape_elements(draw_opt2),
        15: shape_elements(draw_opt3),
        17: shape_elements(draw_opt4),
    }

    with zipfile.ZipFile(MASTER, "r") as zin:
        names = zin.namelist()
        if "ppt/slides/slide36.xml" in names:
            raise SystemExit("slide36 already present — abort")
        if 'r:id="rId41"' in zin.read("ppt/presentation.xml").decode("utf-8"):
            raise SystemExit("rId41 already in presentation.xml")

        s35 = zin.read("ppt/slides/slide35.xml").decode("utf-8")
        s35_rels = zin.read("ppt/slides/_rels/slide35.xml.rels")
        s36 = replace_texts(s35, T4_TEXTS).encode("utf-8")

        new_slides: dict[str, bytes] = {}
        new_rels: dict[str, bytes] = {}
        for num, kids in elements.items():
            path = f"ppt/slides/slide{num}.xml"
            rels_path = f"ppt/slides/_rels/slide{num}.xml.rels"
            new_slides[path] = inject_shapes(zin.read(path), kids)
            new_rels[rels_path] = strip_image_rels(zin.read(rels_path))
            # Confirm no leftover pictures / no groups.
            root = etree.fromstring(new_slides[path])
            if root.findall(f".//{{{NS_P}}}pic"):
                raise RuntimeError(f"slide {num} still has a picture")
            if root.findall(f".//{{{NS_P}}}grpSp"):
                raise RuntimeError(f"slide {num} has a group")

        pres = zin.read("ppt/presentation.xml").decode("utf-8")
        pres_rels = zin.read("ppt/_rels/presentation.xml.rels").decode("utf-8")
        ct = zin.read("[Content_Types].xml").decode("utf-8")
        pres_new = pres.replace(
            "</p:sldIdLst>",
            '<p:sldId id="291" r:id="rId41"/></p:sldIdLst>',
            1,
        ).encode("utf-8")
        extra_rel = (
            '<Relationship Id="rId41" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" '
            'Target="slides/slide36.xml"/>'
        )
        rels_new = pres_rels.replace("</Relationships>", extra_rel + "</Relationships>", 1).encode("utf-8")
        extra_ct = (
            '<Override PartName="/ppt/slides/slide36.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
        )
        needle = (
            '<Override PartName="/ppt/slides/slide35.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
        )
        if needle not in ct:
            raise RuntimeError("slide35 Override not found")
        ct_new = ct.replace(needle, needle + extra_ct, 1).encode("utf-8")

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == "ppt/presentation.xml":
                    data = pres_new
                elif item.filename == "ppt/_rels/presentation.xml.rels":
                    data = rels_new
                elif item.filename == "[Content_Types].xml":
                    data = ct_new
                elif item.filename in new_slides:
                    data = new_slides[item.filename]
                elif item.filename in new_rels:
                    data = new_rels[item.filename]
                zout.writestr(item, data, compress_type=item.compress_type)
            zi = zipfile.ZipInfo("ppt/slides/slide36.xml")
            zi.compress_type = zipfile.ZIP_DEFLATED
            zout.writestr(zi, s36)
            zi = zipfile.ZipInfo("ppt/slides/_rels/slide36.xml.rels")
            zi.compress_type = zipfile.ZIP_DEFLATED
            zout.writestr(zi, s35_rels)

    MASTER.write_bytes(buf.getvalue())
    counts = {n: len(elements[n]) for n in (11, 13, 15, 17)}
    print(f"backup {bak.name}")
    print(f"wrote {MASTER.name}")
    print(f"  native ungrouped shapes: {counts}")
    print("  new slide 36 Option 4 T4/ASBR appendix")


if __name__ == "__main__":
    main()
