#!/usr/bin/env python3
"""Surgical master-PPTX edit: Type-3 row on slide 27 + append experimental ESI slide.

Does not rewrite any other slide text. Does not regenerate the deck.
Writes docs/EDA-3-site-overlay-options-RFC.pptx after a timestamped .bak.
"""
from __future__ import annotations

import datetime as dt
import io
import re
import shutil
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
MASTER = REPO / "docs" / "EDA-3-site-overlay-options-RFC.pptx"

T3_TYPE = "3  IMET"
T3_WHAT = (
    "Inclusive Multicast Ethernet Tag. BUM flood list for the EVI — "
    "every PE in the BD needs it."
)
T3_WHERE = (
    "Used on every D5 in vnet-l2 (NH = remote VTEPs). Fundamental for BUM, "
    "not optional. F2iso: remotes drop the isolated VTEP from this list."
)

EXP_TEXTS = [
    "Appendix — EXPERIMENTAL: stretched ESI across sites",
    "Option 2 CP-only  ·  2026-08-28  ·  rare / not a production design",
    "RT",
    "What the control plane does",
    "What we saw (leaf-1 / leaf-3 / leaf-4)",
    "1  EAD",
    "Aliasing + MAX-ET. Import RT is the EVI. Every PE in the BD installs it.",
    "leaf-3 and leaf-4 both used T1 for ESI-02 (NH 11.0.0.4). A foreign PE still installs T1.",
    "2  MAC/IP",
    "MAC reachability for the stretched BD. Follows the EVI, not ESI membership.",
    "Not the DF/ESI test. Service MACs still stretch with the BD.",
    "3  IMET",
    "BUM flood list for the EVI. Every PE in the BD must have it. Fundamental, not optional.",
    "Stretches with the BD. Remotes drop a VTEP from T3 when that PE overlay is gone (F2iso).",
    "4  ES",
    "ES-import RT. Only PEs that own this ESI import Type-4 (DF / ES discovery).",
    "leaf-3 used T4 from leaf-1. leaf-4 did not. leaf-1 had no T4 from leaf-3 (leaf-3 LAG Down).",
    (
        "•  Setup: lag-client-1 members leaf-1 e1-5 + leaf-3 e1-5; same auto ESI-02. "
        "EDA accepted cross-site members. LAG Degraded: leaf-3 LACP Down (still cabled "
        "to client-3). No dataplane intended."
    ),
    (
        "•  RRs at site-1 and site-2 reflected ESI-02 T4 from 11.0.0.4; no T4 from "
        "11.0.0.7. ESI-03 T4 withdrawn. Spines reflect — they do not run DF."
    ),
    (
        "•  Clear CP split: Type-4 is same-ESI only. Type-1 / Type-2 / Type-3 stretch "
        "to every PE in the EVI. Stretching the ESI across sites only changes who "
        "imports Type-4."
    ),
]


def _tr_blocks(xml: str) -> list[str]:
    return re.findall(r"<a:tr\b[\s\S]*?</a:tr>", xml)


def _set_row_texts(row_xml: str, texts: list[str]) -> str:
    it = iter(texts)

    def repl(_m: re.Match[str]) -> str:
        t = next(it)
        return f"<a:t>{t}</a:t>"

    out, n = re.subn(r"<a:t>[^<]*</a:t>", repl, row_xml)
    if n != len(texts):
        raise RuntimeError(f"row text count {n} != {len(texts)}")
    try:
        next(it)
        raise RuntimeError("unused row texts")
    except StopIteration:
        pass
    return out


def _scale_tr_heights(xml: str, num: int, den: int) -> str:
    def repl(m: re.Match[str]) -> str:
        h = int(round(int(m.group(1)) * num / den))
        return f'<a:tr h="{h}"'

    return re.sub(r'<a:tr h="(\d+)"', repl, xml)


def patch_slide27(xml: str) -> str:
    rows = _tr_blocks(xml)
    if len(rows) != 5:
        raise RuntimeError(f"slide 27 expected 5 table rows, got {len(rows)}")
    # header, T1, T2, T4, T5 — insert T3 after T2
    t2 = rows[2]
    if "2  MAC/IP" not in t2:
        raise RuntimeError("slide 27 T2 row not found")
    t3 = _set_row_texts(t2, [T3_TYPE, T3_WHAT, T3_WHERE])
    xml = xml.replace(rows[3], t3 + rows[3], 1)
    xml = _scale_tr_heights(xml, 5, 6)
    old = "Inter-site Type-1/2 is reflected"
    new = "Inter-site Type-1/2/3 is reflected"
    if old not in xml:
        raise RuntimeError("slide 27 Type-1/2 footer bullet not found")
    xml = xml.replace(old, new, 1)
    return xml


def make_slide34(slide27_xml: str, rels: bytes) -> tuple[bytes, bytes]:
    texts = re.findall(r"<a:t>[^<]*</a:t>", slide27_xml)
    if len(texts) != len(EXP_TEXTS):
        raise RuntimeError(f"slide 27 text runs {len(texts)} != {len(EXP_TEXTS)}")
    it = iter(EXP_TEXTS)

    def repl(_m: re.Match[str]) -> str:
        return f"<a:t>{next(it)}</a:t>"

    xml = re.sub(r"<a:t>[^<]*</a:t>", repl, slide27_xml)
    try:
        next(it)
        raise RuntimeError("unused experimental texts")
    except StopIteration:
        pass
    return xml.encode("utf-8"), rels


def patch_presentation(xml: str) -> str:
    marker = "</p:sldIdLst>"
    if marker not in xml:
        raise RuntimeError("presentation.xml missing sldIdLst")
    extra = '<p:sldId id="289" r:id="rId39"/>'
    if extra in xml:
        raise RuntimeError("slide 34 already in presentation.xml")
    return xml.replace(marker, extra + marker, 1)


def patch_rels(xml: str) -> str:
    extra = (
        '<Relationship Id="rId39" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" '
        'Target="slides/slide34.xml"/>'
    )
    if "rId39" in xml:
        raise RuntimeError("rId39 already present")
    return xml.replace("</Relationships>", extra + "</Relationships>", 1)


def patch_content_types(xml: str) -> str:
    extra = (
        '<Override PartName="/ppt/slides/slide34.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
    )
    if "/ppt/slides/slide34.xml" in xml:
        raise RuntimeError("slide34 already in Content_Types")
    needle = (
        '<Override PartName="/ppt/slides/slide33.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
    )
    if needle not in xml:
        raise RuntimeError("slide33 Override not found")
    return xml.replace(needle, needle + extra, 1)


def main() -> None:
    if not MASTER.exists():
        raise SystemExit(f"missing {MASTER}")
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    bak = MASTER.with_name(f"{MASTER.name}.bak-exp-{stamp}")
    shutil.copy2(MASTER, bak)

    with zipfile.ZipFile(MASTER, "r") as zin:
        s27 = zin.read("ppt/slides/slide27.xml").decode("utf-8")
        rels = zin.read("ppt/slides/_rels/slide27.xml.rels")
        pres = zin.read("ppt/presentation.xml").decode("utf-8")
        pres_rels = zin.read("ppt/_rels/presentation.xml.rels").decode("utf-8")
        ct = zin.read("[Content_Types].xml").decode("utf-8")
        s34, s34_rels = make_slide34(s27, rels)
        s27_new = patch_slide27(s27).encode("utf-8")
        pres_new = patch_presentation(pres).encode("utf-8")
        rels_new = patch_rels(pres_rels).encode("utf-8")
        ct_new = patch_content_types(ct).encode("utf-8")

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == "ppt/slides/slide27.xml":
                    data = s27_new
                elif item.filename == "ppt/presentation.xml":
                    data = pres_new
                elif item.filename == "ppt/_rels/presentation.xml.rels":
                    data = rels_new
                elif item.filename == "[Content_Types].xml":
                    data = ct_new
                zout.writestr(item, data, compress_type=item.compress_type)
            zi = zipfile.ZipInfo("ppt/slides/slide34.xml")
            zi.compress_type = zipfile.ZIP_DEFLATED
            zout.writestr(zi, s34)
            zi = zipfile.ZipInfo("ppt/slides/_rels/slide34.xml.rels")
            zi.compress_type = zipfile.ZIP_DEFLATED
            zout.writestr(zi, s34_rels)

    MASTER.write_bytes(buf.getvalue())
    print(f"backup {bak.name}")
    print(f"wrote {MASTER.name}  (slide 27 +T3, new slide 34 experimental ESI)")


if __name__ == "__main__":
    main()
