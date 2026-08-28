#!/usr/bin/env python3
"""Draw Option 1/2/3/4 diagrams with exact endpoints.

Local overlay/underlay stays inside a site and terminates on local boxes.
WAN / wanCore stays on the spine/GW row (high arcs — never sag into leaves).
No leaf–leaf cables. Writes docs/pptx-assets/opt{1,2,3,4}-*.png.
Does not write the PPTX master.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[1] / "docs" / "pptx-assets"
W, H = 1920, 980

NAVY = (0x00, 0x11, 0x35)
BLUE = (0x00, 0x5A, 0xFF)
TEAL = (0x0D, 0x73, 0x7A)
GREEN = (0x0B, 0x7A, 0x3B)
ORANGE = (0xE0, 0x7A, 0x00)
PURPLE = (0x6B, 0x3F, 0xA0)
RED = (0xC0, 0x39, 0x2B)
WHITE = (255, 255, 255)
DARK = (0x33, 0x33, 0x33)
MID = (0x5C, 0x67, 0x70)
PALE = (0xF4, 0xF6, 0xF8)
SILVER = (0xC8, 0xCE, 0xD4)
SITE_BG = (0xEE, 0xF1, 0xF5)
SPINE_FILL = (0x00, 0x3A, 0x7A)
LEAF_FILL = (0x1A, 0x8A, 0x8A)


def _font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/mnt/c/Windows/Fonts/arialbd.ttf" if bold else "/mnt/c/Windows/Fonts/arial.ttf",
    ]
    for p in candidates:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def dash_line(draw: ImageDraw.ImageDraw, a, b, color, width=4, dash=14, gap=10):
    x1, y1 = a
    x2, y2 = b
    dx, dy = x2 - x1, y2 - y1
    length = max((dx * dx + dy * dy) ** 0.5, 1)
    n = int(length)
    on = True
    dist = 0.0
    while dist < length:
        seg = dash if on else gap
        t0 = dist / length
        t1 = min((dist + seg) / length, 1.0)
        p0 = (x1 + dx * t0, y1 + dy * t0)
        p1 = (x1 + dx * t1, y1 + dy * t1)
        if on:
            draw.line([p0, p1], fill=color, width=width)
        dist += seg
        on = not on


def high_arc(draw, a, b, color, width=4, dash=False, lift=70):
    """Quadratic arc that stays ABOVE both endpoints (spine row only)."""
    x1, y1 = a
    x2, y2 = b
    mx = (x1 + x2) / 2
    my = min(y1, y2) - lift
    pts = []
    steps = 36
    for i in range(steps + 1):
        t = i / steps
        x = (1 - t) * (1 - t) * x1 + 2 * (1 - t) * t * mx + t * t * x2
        y = (1 - t) * (1 - t) * y1 + 2 * (1 - t) * t * my + t * t * y2
        pts.append((x, y))
    if not dash:
        draw.line(pts, fill=color, width=width)
        return
    for i in range(0, len(pts) - 1, 2):
        draw.line([pts[i], pts[min(i + 1, len(pts) - 1)]], fill=color, width=width)


def rounded(draw, box, fill, outline=NAVY, width=2, radius=18):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def text_c(draw, xy, text, font, fill=NAVY):
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text((xy[0] - tw / 2, xy[1] - th / 2), text, font=font, fill=fill)


class Box:
    def __init__(self, x, y, w, h):
        self.x, self.y, self.w, self.h = x, y, w, h

    @property
    def cx(self):
        return self.x + self.w / 2

    @property
    def cy(self):
        return self.y + self.h / 2

    @property
    def top(self):
        return (self.cx, self.y)

    @property
    def bot(self):
        return (self.cx, self.y + self.h)

    def side(self, other_cx):
        if other_cx >= self.cx:
            return (self.x + self.w, self.cy)
        return (self.x, self.cy)


def site_geometry(i: int):
    """i in 0,1,2. Returns site box + two spines + two leaves."""
    margin = 40
    gap = 36
    sw = (W - 2 * margin - 2 * gap) / 3
    sx = margin + i * (sw + gap)
    sy, sh = 88, 720
    site = Box(sx, sy, sw, sh)
    pad = 36
    dw, dh = 150, 78
    # spines
    s1 = Box(sx + pad + 20, sy + 78, dw, dh)
    s2 = Box(sx + sw - pad - dw - 20, sy + 78, dw, dh)
    # leaves
    l1 = Box(sx + pad + 20, sy + 330, dw, dh)
    l2 = Box(sx + sw - pad - dw - 20, sy + 330, dw, dh)
    return site, (s1, s2), (l1, l2)


def draw_spine(draw, b: Box, label: str, sub: str = ""):
    # cylinder: ellipse top + body + ellipse bottom
    x, y, w, h = b.x, b.y, b.w, b.h
    eh = 18
    draw.rectangle((x, y + eh / 2, x + w, y + h - eh / 2), fill=SPINE_FILL)
    draw.ellipse((x, y + h - eh, x + w, y + h), fill=SPINE_FILL)
    draw.ellipse((x, y, x + w, y + eh), fill=BLUE)
    text_c(draw, (b.cx, b.cy - 4), label, _font(15, True), WHITE)
    if sub:
        text_c(draw, (b.cx, b.cy + 16), sub, _font(12), (0xD0, 0xE4, 0xFF))


def draw_leaf(draw, b: Box, label: str, sub: str = ""):
    rounded(draw, (b.x, b.y, b.x + b.w, b.y + b.h), LEAF_FILL, NAVY, 2, 12)
    text_c(draw, (b.cx, b.cy - 8), label, _font(15, True), WHITE)
    if sub:
        text_c(draw, (b.cx, b.cy + 14), sub, _font(12), (0xE8, 0xFF, 0xFF))


def draw_clients(draw, leaves, site_i: int):
    """Real lab cabling: odd client A/A to both leaves; even client SH on even leaf."""
    l1, l2 = leaves
    n_mh = site_i * 2 + 1
    n_sh = site_i * 2 + 2
    cw, ch = 90, 38
    mid = (l1.cx + l2.cx) / 2
    y = l1.y + l1.h + 36
    mh = Box(mid - cw - 8, y, cw, ch)
    sh = Box(mid + 8, y, cw, ch)
    draw.line([l1.bot, (mh.cx - 14, mh.y)], fill=DARK, width=3)
    draw.line([l2.bot, (mh.cx + 14, mh.y)], fill=DARK, width=3)
    draw.line([l2.bot, sh.top], fill=MID, width=3)
    rounded(draw, (mh.x, mh.y, mh.x + mh.w, mh.y + mh.h), (0xE8, 0xEE, 0xF4), NAVY, 2, 8)
    rounded(draw, (sh.x, sh.y, sh.x + sh.w, sh.y + sh.h), (0xE8, 0xEE, 0xF4), NAVY, 2, 8)
    text_c(draw, (mh.cx, mh.cy - 7), f"c{n_mh} A/A", _font(13, True), NAVY)
    text_c(draw, (mh.cx, mh.cy + 10), "e1-5 + e1-6", _font(10), MID)
    text_c(draw, (sh.cx, sh.cy - 7), f"c{n_sh} SH", _font(13, True), NAVY)
    text_c(draw, (sh.cx, sh.cy + 10), "e1-5", _font(10), MID)


def legend(draw, items, y=H - 78):
    x = 48
    f = _font(15)
    for color, style, label in items:
        x1, x2 = x, x + 46
        y1 = y + 10
        if style == "solid":
            draw.line([(x1, y1), (x2, y1)], fill=color, width=5)
        elif style == "dash":
            dash_line(draw, (x1, y1), (x2, y1), color, width=5, dash=8, gap=6)
        elif style == "arc":
            dash_line(draw, (x1, y1), (x2, y1), color, width=5, dash=8, gap=6)
        draw.text((x2 + 8, y1 - 10), label, font=f, fill=DARK)
        bbox = draw.textbbox((0, 0), label, font=f)
        x = x2 + 18 + (bbox[2] - bbox[0]) + 28


def banner(draw, text, fill=NAVY, y=H - 42):
    draw.rectangle((0, y, W, H), fill=fill)
    text_c(draw, (W / 2, y + 20), text, _font(18, True), WHITE)


def local_underlay(draw, spines, leaves, color=TEAL, width=5):
    """Each leaf to both local spines. No leaf–leaf."""
    for lf in leaves:
        for sp in spines:
            draw.line([lf.top, sp.bot], fill=color, width=width)


def local_overlay_green(draw, spines, leaves):
    """Dashed green: each local spine to each local leaf. Offset so it does not sit on teal."""
    for lf in leaves:
        for sp in spines:
            a = (lf.top[0] + 10, lf.top[1])
            b = (sp.bot[0] + 10, sp.bot[1])
            dash_line(draw, a, b, GREEN, width=4, dash=12, gap=8)


def parallel_underlay_overlay(draw, spines, leaves):
    """Option 3: two distinct lines on each ISL — teal underlay + orange overlay."""
    for lf in leaves:
        for sp in spines:
            draw.line(
                [(lf.top[0] - 12, lf.top[1]), (sp.bot[0] - 12, sp.bot[1])],
                fill=TEAL,
                width=5,
            )
            draw.line(
                [(lf.top[0] + 14, lf.top[1]), (sp.bot[0] + 14, sp.bot[1])],
                fill=ORANGE,
                width=5,
            )


def wan_2x2(draw, sites_spines, color=ORANGE, width=4, dash=False, lift=62):
    """2x2 mesh between adjacent site spine pairs. Spine-row arcs only."""
    for i in range(len(sites_spines) - 1):
        a_pair = sites_spines[i]
        b_pair = sites_spines[i + 1]
        pairs = [
            (a_pair[0].side(b_pair[0].cx), b_pair[0].side(a_pair[0].cx), lift),
            (a_pair[0].side(b_pair[1].cx), b_pair[1].side(a_pair[0].cx), lift + 22),
            (a_pair[1].side(b_pair[0].cx), b_pair[0].side(a_pair[1].cx), lift + 10),
            (a_pair[1].side(b_pair[1].cx), b_pair[1].side(a_pair[1].cx), lift + 32),
        ]
        for p0, p1, lf in pairs:
            if dash:
                high_arc(draw, p0, p1, color, width=width, dash=True, lift=lf)
            else:
                high_arc(draw, p0, p1, color, width=width, dash=False, lift=lf)


def intra_spine(draw, spines, color=NAVY, width=4):
    """Intra-site spine–spine (c3/c4 Internal). Not leaf–leaf."""
    a, b = spines
    y = a.cy
    draw.line([(a.x + a.w, y), (b.x, y)], fill=color, width=width)


def new_canvas(title: str):
    img = Image.new("RGB", (W, H), WHITE)
    draw = ImageDraw.Draw(img)
    draw.rectangle((0, 0, W, 64), fill=NAVY)
    draw.text((36, 16), title, font=_font(28, True), fill=WHITE)
    return img, draw


def draw_opt1():
    img, draw = new_canvas("Option 1 — one Fabric • eBGP underlay • iBGP EVPN overlay")
    all_spines = []
    all_leaves = []
    site_spines = []
    laid_out = []
    asns = [("SITE 1", "ASN 101", "ASN 65101"), ("SITE 2", "ASN 101", "ASN 65201"), ("SITE 3", "ASN 101", "ASN 65301")]
    for i, (name, sasn, lasn) in enumerate(asns):
        site, spines, leaves = site_geometry(i)
        rounded(draw, (site.x, site.y, site.x + site.w, site.y + site.h), SITE_BG, SILVER, 2, 28)
        text_c(draw, (site.cx, site.y + 28), name, _font(22, True), NAVY)
        text_c(draw, (site.cx, site.y + 54), sasn, _font(14), MID)
        site_spines.append(spines)
        all_spines.extend(spines)
        all_leaves.extend(leaves)
        laid_out.append((spines, leaves, lasn))
        local_underlay(draw, spines, leaves)
        intra_spine(draw, spines)
    # Overlay mesh then WAN arcs, then icons on top so lines never cover labels.
    for lf in all_leaves:
        for sp in all_spines:
            dash_line(
                draw,
                (lf.top[0] - 8, lf.top[1]),
                (sp.bot[0] - 8, sp.bot[1]),
                GREEN,
                width=3,
                dash=10,
                gap=8,
            )
    wan_2x2(draw, site_spines, color=NAVY, width=4, dash=False, lift=58)
    for i, (spines, leaves, lasn) in enumerate(laid_out):
        for sp, lab in zip(spines, ("spine-1", "spine-2")):
            draw_spine(draw, sp, lab)
        for lf, lab in zip(leaves, ("leaf-1", "leaf-2")):
            draw_leaf(draw, lf, lab, lasn)
        draw_clients(draw, leaves, i)
    legend(
        draw,
        [
            (TEAL, "solid", "Underlay eBGP (leaf–spine, local)"),
            (GREEN, "dash", "iBGP EVPN (every D5 to all six RRs)"),
            (NAVY, "solid", "same-AS Internal / WAN 2×2 (spine layer)"),
        ],
    )
    banner(draw, "Every D5 (leaf) establishes iBGP EVPN sessions to ALL six Routing Reflectors (spines).  No leaf–leaf cables.")
    img.save(OUT / "opt1-ibgp-one-fabric.png", "PNG")
    print("wrote", OUT / "opt1-ibgp-one-fabric.png")


def draw_opt2():
    img, draw = new_canvas("Option 2 — three Fabrics • per-site Clos • WAN interconnect")
    site_spines = []
    labels = [
        ("SITE 1 ASN 105", ("Spine 1A (local RR)", "Spine 1B (local RR)"), ("Leaf 1A (D5) 65101", "Leaf 1B (D5) 65102")),
        ("SITE 2 ASN 101", ("Spine 2A (local RR)", "Spine 2B (local RR)"), ("Leaf 2A (D5) 65201", "Leaf 2B (D5) 65202")),
        ("SITE 3 ASN 103", ("Spine 3A (local RR)", "Spine 3B (local RR)"), ("Leaf 3A (D5) 65301", "Leaf 3B (D5) 65302")),
    ]
    for i, (name, sl, ll) in enumerate(labels):
        site, spines, leaves = site_geometry(i)
        rounded(draw, (site.x, site.y, site.x + site.w, site.y + site.h), SITE_BG, SILVER, 2, 28)
        text_c(draw, (site.cx, site.y + 28), name, _font(20, True), NAVY)
        site_spines.append(spines)
        # local underlay (teal) then local overlay (green dashed) — both stay in-site
        local_underlay(draw, spines, leaves)
        local_overlay_green(draw, spines, leaves)
        for sp, lab in zip(spines, sl):
            draw_spine(draw, sp, lab.split(" (")[0], "local RR")
        for lf, lab in zip(leaves, ll):
            draw_leaf(draw, lf, lab.split(" (")[0], lab.split(") ")[-1] if ") " in lab else "")
        draw_clients(draw, leaves, i)
    # WAN eBGP 2x2 — solid orange, spine row only
    wan_2x2(draw, site_spines, color=ORANGE, width=4, dash=False, lift=54)
    # RR-RR iBGP — dashed orange, higher so it cannot hit leaves
    wan_2x2(draw, site_spines, color=ORANGE, width=3, dash=True, lift=96)
    legend(
        draw,
        [
            (TEAL, "solid", "underlay eBGP leaf–spine LOCAL only"),
            (GREEN, "dash", "iBGP EVPN local RR only (D5 to local spine pair)"),
            (ORANGE, "solid", "WAN eBGP 2×2 mesh between sites at spine layer"),
            (ORANGE, "dash", "RR–RR iBGP EVPN between sites"),
        ],
    )
    banner(draw, "Leaves never peer remote RRs   ·   No leaf–leaf cables   ·   VXLAN is D5-to-D5 in the dataplane (not a drawn cable)")
    img.save(OUT / "opt2-three-fabrics.png", "PNG")
    print("wrote", OUT / "opt2-three-fabrics.png")


def draw_opt3():
    img, draw = new_canvas("Option 3 — one Fabric • eBGP underlay and overlay • SROS as Clos spine")
    site_spines = []
    labs = [
        ("SITE 1", "11.0.0.1", "11.0.0.2", "Site-1 Leaf-1", "Site-1 Leaf-2", "10.1.1.1  ASN 65101", "10.1.1.2  ASN 65101"),
        ("SITE 2", "11.0.0.1", "11.0.0.2", "Site-2 Leaf-1", "Site-2 Leaf-2", "10.2.1.1  ASN 65201", "10.2.1.2  ASN 65201"),
        ("SITE 3", "11.0.0.1", "11.0.0.2", "Site-3 Leaf-1", "Site-3 Leaf-2", "10.3.1.1  ASN 65301", "10.3.1.2  ASN 65301"),
    ]
    boxes = []
    for i, (name, sa, sb, la, lb, las, lbs) in enumerate(labs):
        site, spines, leaves = site_geometry(i)
        rounded(draw, (site.x, site.y, site.x + site.w, site.y + site.h), SITE_BG, SILVER, 2, 28)
        text_c(draw, (site.cx, site.y + 22), name, _font(20, True), NAVY)
        text_c(draw, (site.cx, site.y + 48), "Spine ASN (shared) 101", _font(13), MID)
        site_spines.append(spines)
        boxes.append((site, spines, leaves))
        # TWO lines per ISL: teal underlay + orange overlay (never a mixed colour)
        parallel_underlay_overlay(draw, spines, leaves)
        for sp, lab in zip(spines, (sa, sb)):
            draw_spine(draw, sp, lab)
        for lf, lab, sub in zip(leaves, (la, lb), (las, lbs)):
            draw_leaf(draw, lf, lab, sub)
        draw_clients(draw, leaves, i)
    # Intersite: TWO lines — navy Internal WAN + orange overlay (same ISLs, distinct strokes)
    wan_2x2(draw, site_spines, color=NAVY, width=5, dash=False, lift=50)
    wan_2x2(draw, site_spines, color=ORANGE, width=4, dash=False, lift=78)
    # Site-2 callouts
    _, sp2, lf2 = boxes[1]
    callout(draw, (sp2[1].x + sp2[1].w + 8, lf2[0].y - 40), "1  Type-5 originated at a site-2 leaf  NH=VTEP")
    callout(draw, (sp2[1].x - 20, sp2[1].y + sp2[1].h + 8), "2  next-hop-self rewrites NH to spine 11.0.0.2")
    # Site-3 failure
    _, sp3, lf3 = boxes[2]
    dash_line(draw, sp3[1].bot, lf3[0].top, PURPLE, width=4, dash=10, gap=7)
    callout(draw, (lf3[0].x - 10, lf3[0].y + lf3[0].h + 8), "3  installs spine NH  •  no VNET")
    # red X near site-3 leaf-1
    x0, y0 = lf3[0].cx + 70, lf3[0].cy
    draw.ellipse((x0 - 16, y0 - 16, x0 + 16, y0 + 16), fill=RED)
    text_c(draw, (x0, y0), "X", _font(18, True), WHITE)
    legend(
        draw,
        [
            (TEAL, "solid", "Underlay eBGP"),
            (NAVY, "solid", "Spine–spine WAN (Internal) same AS"),
            (ORANGE, "solid", "Overlay eBGP EVPN (same ISLs, separate stroke)"),
            (PURPLE, "dash", "VXLAN attempt (fails)"),
        ],
        y=H - 84,
    )
    banner(draw, "FAIL — SROS spine NHS  •  RFC 8365 §10.2 ASBR anti-pattern", fill=RED)
    img.save(OUT / "opt3-ebgp-ol-fail.png", "PNG")
    print("wrote", OUT / "opt3-ebgp-ol-fail.png")


def callout(draw, xy, text):
    f = _font(13, True)
    bbox = draw.textbbox((0, 0), text, font=f)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad = 8
    x, y = xy
    draw.rounded_rectangle((x, y, x + tw + 2 * pad, y + th + 2 * pad), radius=8, fill=(0xFD, 0xE8, 0xE8), outline=RED, width=2)
    draw.text((x + pad, y + pad), text, font=f, fill=RED)


def draw_opt4():
    """D5 = leaf, SR-1 = unique-ASN borderleaf/GW. wanEdge local only; wanCore on GW row."""
    img, draw = new_canvas("Option 4 — D5 leaf + SR-1 borderleaf/GW • eBGP UL+OL • unique ASN")
    site_gws = []
    labels = [
        ("SITE 1", ("AS 101", "AS 102"), ("AS 11", "AS 12")),
        ("SITE 2", ("AS 105", "AS 106"), ("AS 15", "AS 16")),
        ("SITE 3", ("AS 109", "AS 110"), ("AS 19", "AS 20")),
    ]
    for i, (name, gwas, las) in enumerate(labels):
        site, gws, leaves = site_geometry(i)
        rounded(draw, (site.x, site.y, site.x + site.w, site.y + site.h), SITE_BG, SILVER, 2, 28)
        text_c(draw, (site.cx, site.y + 28), name, _font(22, True), NAVY)
        site_gws.append(gws)
        # wanEdge: each D5 to BOTH local GWs only. Two strokes = underlay + overlay eBGP on the same ISL.
        parallel_underlay_overlay(draw, gws, leaves)
        # intra-site wanCore (c3/c4) between the two GWs — stays on the GW row
        intra_spine(draw, gws, color=ORANGE, width=5)
        for gw, lab in zip(gws, gwas):
            draw_spine(draw, gw, "SR-1", lab)
        for lf, lab in zip(leaves, las):
            draw_leaf(draw, lf, "D5 leaf", lab)
        draw_clients(draw, leaves, i)
    # wanCore 2x2 between sites — GW-row arcs only, never to a leaf
    wan_2x2(draw, site_gws, color=ORANGE, width=4, dash=False, lift=54)
    # second stroke: overlay eBGP on the same wanCore ISLs
    wan_2x2(draw, site_gws, color=ORANGE, width=3, dash=True, lift=86)
    legend(
        draw,
        [
            (TEAL, "solid", "wanEdge eBGP leaf–to–local borderleaf (underlay)"),
            (ORANGE, "solid", "wanEdge overlay + wanCore eBGP (GW row 2×2; intra-site c3/c4)"),
            (ORANGE, "dash", "overlay eBGP on wanCore (same ISLs, separate stroke)"),
        ],
    )
    banner(draw, "NH stays D5 VTEP   ·   No RR cluster   ·   not RFC 7938 Clos spine   ·   No leaf–leaf cables")
    img.save(OUT / "opt4-bl-wan.png", "PNG")
    print("wrote", OUT / "opt4-bl-wan.png")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    draw_opt1()
    draw_opt2()
    draw_opt3()
    draw_opt4()
