#!/usr/bin/env python3
"""Append Option 4 local-AllActive L2 appendix. Does not rewrite other slides."""
from __future__ import annotations

import datetime as dt
import io
import re
import shutil
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
MASTER = REPO / "docs" / "EDA-3-site-overlay-options-RFC.pptx"

# Clone of slide 34: title, subtitle, 5x3 table, 3 footer bullets = 20 runs.
TEXTS = [
    "Appendix — Option 4: local AllActive L2",
    "eBGP UL+OL  ·  ESI stays on one site  ·  2026-08-28  ·  not a stretched ES",
    "Topic",
    "Covered on Option 4?",
    "What we saw",
    "Local ESI only",
    "Cross-site Type-4 is not required.",
    "RFC never needed a foreign PE to import Type-4. Stretching the ES is the rare case.",
    "Type-1 aliasing (unicast A/A)",
    "Yes — remotes install T1 for all three ESIs.",
    "Stretched BD unicast AllActive works. L2 ping 172.16.100.x = 0% loss (some +dup).",
    "Type-4 DF (local pair)",
    "No — T4 empty on leaf-1/2/3/4.",
    "leaf-3 does not see leaf-4 Type-4. DF is not RFC-complete even when ESI is local.",
    "Failures we tested",
    "Not 100%.",
    "F2iso still needs the edge shut (host hash). L2 fail matrix not re-run on Option 4.",
    (
        "•  If AllActive ESI is always local, eBGP UL+OL is OK for stretched-BD "
        "unicast AllActive (Type-1 + Type-2). Type-4 across sites is not the requirement."
    ),
    (
        "•  It is not a complete MH control plane: Type-4 is missing between the two "
        "local PEs. BUM/DF can duplicate; that is the hole, not remote aliasing."
    ),
    (
        "•  F2iso black-hole is host hashing onto an isolated member while the LAG "
        "is still up — overlay option does not fix that. Shut the edge, then restore."
    ),
]


def replace_texts(xml: str, texts: list[str]) -> str:
    found = re.findall(r"<a:t>[^<]*</a:t>", xml)
    if len(found) != len(texts):
        raise RuntimeError(f"text runs {len(found)} != {len(texts)}")
    it = iter(texts)

    def repl(_m: re.Match[str]) -> str:
        return f"<a:t>{next(it)}</a:t>"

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
    bak = MASTER.with_name(f"{MASTER.name}.bak-opt4-l2-{stamp}")
    shutil.copy2(MASTER, bak)

    with zipfile.ZipFile(MASTER, "r") as zin:
        names = zin.namelist()
        if "ppt/slides/slide35.xml" in names:
            raise SystemExit("slide35 already present — abort")
        s34 = zin.read("ppt/slides/slide34.xml").decode("utf-8")
        rels = zin.read("ppt/slides/_rels/slide34.xml.rels")
        pres = zin.read("ppt/presentation.xml").decode("utf-8")
        pres_rels = zin.read("ppt/_rels/presentation.xml.rels").decode("utf-8")
        ct = zin.read("[Content_Types].xml").decode("utf-8")
        s35 = replace_texts(s34, TEXTS).encode("utf-8")

        if 'r:id="rId40"' in pres:
            raise SystemExit("rId40 already in presentation.xml")
        pres_new = pres.replace(
            "</p:sldIdLst>",
            '<p:sldId id="290" r:id="rId40"/></p:sldIdLst>',
            1,
        ).encode("utf-8")
        extra_rel = (
            '<Relationship Id="rId40" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" '
            'Target="slides/slide35.xml"/>'
        )
        if "rId40" in pres_rels:
            raise SystemExit("rId40 already in rels")
        rels_new = pres_rels.replace(
            "</Relationships>", extra_rel + "</Relationships>", 1
        ).encode("utf-8")
        extra_ct = (
            '<Override PartName="/ppt/slides/slide35.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
        )
        needle = (
            '<Override PartName="/ppt/slides/slide34.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
        )
        if needle not in ct:
            raise RuntimeError("slide34 Override not found")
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
                zout.writestr(item, data, compress_type=item.compress_type)
            zi = zipfile.ZipInfo("ppt/slides/slide35.xml")
            zi.compress_type = zipfile.ZIP_DEFLATED
            zout.writestr(zi, s35)
            zi = zipfile.ZipInfo("ppt/slides/_rels/slide35.xml.rels")
            zi.compress_type = zipfile.ZIP_DEFLATED
            zout.writestr(zi, rels)

    MASTER.write_bytes(buf.getvalue())
    print(f"backup {bak.name}")
    print(f"wrote {MASTER.name}  (new slide 35 Option 4 local A/A L2 appendix)")


if __name__ == "__main__":
    main()
