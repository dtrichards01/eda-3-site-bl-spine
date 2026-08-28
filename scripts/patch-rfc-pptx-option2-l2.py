#!/usr/bin/env python3
"""Patch the hand-edited RFC master in place.

Updates Option 2 wording for L2 MH and appends appendix slides.
Never regenerates the deck (slide 3 hardware diagram stays).
"""
from __future__ import annotations

import importlib.util
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("bop", HERE / "build-options-pptx.py")
bop = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bop)

MASTER = bop.MASTER_PPTX
from pptx import Presentation
from pptx.util import Emu, Inches


def _set_para_text(shape, new_text: str, para_idx: int = 0) -> None:
    p = shape.text_frame.paragraphs[para_idx]
    if p.runs:
        p.runs[0].text = new_text
        for r in p.runs[1:]:
            r.text = ""
    else:
        r = p.add_run()
        r.text = new_text


def _shape_by_text(slide, needle: str):
    for sh in slide.shapes:
        if sh.has_text_frame and any(needle == pp.text.strip() for pp in sh.text_frame.paragraphs):
            return sh
    return None


def _shape_contains(slide, needle: str):
    for sh in slide.shapes:
        if sh.has_text_frame and any(needle in pp.text for pp in sh.text_frame.paragraphs):
            return sh
    return None


def patch_option2_card(slide) -> None:
    status = _shape_by_text(slide, "Passed (snapshot)")
    # Two cards share that string (Option 1 and Option 2). Option 2 is the one
    # whose neighboring title shape is "Option 2".
    opt2 = _shape_by_text(slide, "Option 2")
    if opt2 is None:
        raise SystemExit("Option 2 title not found on summary slide")
    # Status box sits to the right of the Option 2 title, same card row.
    for sh in slide.shapes:
        if not sh.has_text_frame:
            continue
        if sh.text_frame.paragraphs[0].text.strip() != "Passed (snapshot)":
            continue
        # Option 2 card is the top-right card (x ~ 6.78).
        if sh.left > Inches(5):
            _set_para_text(sh, "L3 + L2 passed")
            break
    body = _shape_by_text(
        slide,
        "D5s peer only the local SR-1 pair. WAN eBGP underlay. Overlay is iBGP EVPN: local RR, then RR–RR iBGP between sites.",
    )
    if body is None:
        raise SystemExit("Option 2 body not found")
    _set_para_text(
        body,
        "D5s peer only the local SR-1 pair. WAN eBGP underlay. Overlay is iBGP EVPN: local RR, then RR–RR iBGP. Stretched L2 + AllActive ESI MH proven (Type-1 at remote D5s).",
    )
    nh = None
    for sh in slide.shapes:
        if not sh.has_text_frame:
            continue
        if sh.text_frame.paragraphs[0].text.strip() != "Type-5 NH = D5 VTEP":
            continue
        if sh.left > Inches(5) and sh.top < Inches(3.3):
            nh = sh
            break
    if nh is None:
        raise SystemExit("Option 2 NH line not found")
    _set_para_text(nh, "Type-5 NH = D5 VTEP  ·  L2 Type-1/4 via RR")


def patch_option2_picture(slide) -> None:
    sub = _shape_contains(slide, "fail matrix passed")
    if sub is None:
        raise SystemExit("Option 2 picture subtitle not found")
    _set_para_text(
        sub,
        "Per-site Clos + local RR  ·  WAN eBGP underlay  ·  iBGP EVPN (local RR + RR–RR)  ·  L3 + L2 MH passed",
    )


def patch_option2_how(slide) -> None:
    sub = _shape_by_text(slide, "Best RFC Clos + interconnect fit on this hardware")
    if sub is None:
        raise SystemExit("Option 2 how-it-works subtitle not found")
    _set_para_text(
        sub,
        "Best RFC Clos + interconnect fit on this hardware  ·  L2 AllActive MH proven 2026-08-27",
    )
    how = _shape_contains(slide, "Three Fabric CRs (no 4th WAN Fabric)")
    if how is None:
        raise SystemExit("Option 2 how-it-works bullets not found")
    _set_para_text(
        how,
        "•  Three Fabric CRs (no 4th WAN Fabric). D5s peer only the local spine pair. Per-site spine ASN from live Fabric.status (asn-pool reallocates). WAN ISLs are standalone eBGP (no EVPN).",
        0,
    )
    _set_para_text(
        how,
        "•  RR–RR iBGP EVPN (omit nextHopSelf — SROS BGP #12). Type-5 NH = D5 VTEP. Stretched L2 vnet-l2 + AllActive ESI: remote D5s use Type-1 from all three ESIs; Type-4 is same-ESI only.",
        1,
    )
    pros = _shape_contains(slide, "Fail matrix passed (same lab wiring as Option 1).")
    if pros is None:
        raise SystemExit("Option 2 pros not found")
    _set_para_text(
        pros,
        "•  L3 fail matrix passed (2026-08-26). L2 AllActive MH fail matrix passed (2026-08-27).",
        0,
    )
    _set_para_text(
        pros,
        "•  RFC 7432 / 8365: iBGP EVPN, NH = VTEP. Type-1 used at remote sites.",
        2,
    )
    cons = _shape_contains(slide, "More YAML: 3 Fabrics + WAN ISLs + RR–RR peers.")
    if cons is None:
        raise SystemExit("Option 2 cons not found")
    _set_para_text(
        cons,
        "•  More YAML: 3 Fabrics + WAN ISLs + RR–RR peers + LAG + vnet-l2 (appendix).",
        0,
    )


def patch_glance_table(slide) -> None:
    table = None
    for sh in slide.shapes:
        if sh.has_table:
            table = sh.table
            break
    if table is None:
        raise SystemExit("glance table not found")
    cell = table.cell(5, 2)  # Fail matrix / Opt 2
    if "Passed" not in cell.text and "L3 + L2" not in cell.text:
        raise SystemExit(f"unexpected glance cell: {cell.text!r}")
    tf = cell.text_frame
    p = tf.paragraphs[0]
    if p.runs:
        p.runs[0].text = "L3 + L2 passed"
        for r in p.runs[1:]:
            r.text = ""
    else:
        cell.text = "L3 + L2 passed"


def patch_recommendation(slide) -> None:
    sh = _shape_contains(slide, "Option 2 (or Option 1 if one EVPN domain is acceptable).")
    if sh is None:
        raise SystemExit("recommendation Option 2 blurb not found")
    _set_para_text(
        sh,
        "Option 2 (or Option 1 if one EVPN domain is acceptable). D5 = leaf/NVE, SR-1 = shared-ASN spine/RR inside the site, WAN as interconnect with iBGP EVPN RR–RR. L2 AllActive MH + Type-1/4 validated 2026-08-27. Matches 7432, 8365, 9469; 9014 only Partial.",
    )


def already_has_appendix(prs) -> bool:
    for s in prs.slides:
        for sh in s.shapes:
            if sh.has_text_frame and any(
                "Option 2 — L2 multi-homing" in pp.text for pp in sh.text_frame.paragraphs
            ):
                return True
    return False


def main() -> None:
    if not MASTER.exists():
        raise SystemExit(f"master missing: {MASTER}")
    prs = Presentation(str(MASTER))
    if len(prs.slides) < 24:
        raise SystemExit(f"expected >=24 slides, got {len(prs.slides)}")

    # Slide indices are 0-based. Slide 3 (index 2) is the hand-edited diagram — do not touch.
    patch_option2_card(prs.slides[3])
    patch_option2_picture(prs.slides[12])
    patch_option2_how(prs.slides[13])
    patch_glance_table(prs.slides[20])
    patch_recommendation(prs.slides[22])

    if already_has_appendix(prs):
        print("appendix already present — not duplicating")
    else:
        bop.appendix_option2_l2(prs)

    tmp = MASTER.with_name("_rfc-pptx-patch-tmp.pptx")
    prs.save(str(tmp))
    n = bop.sanitize_pptx(tmp)
    shutil.move(str(tmp), str(MASTER))
    print(f"patched {MASTER} slides={len(prs.slides)} sanitized={n}")


if __name__ == "__main__":
    sys.exit(main())
