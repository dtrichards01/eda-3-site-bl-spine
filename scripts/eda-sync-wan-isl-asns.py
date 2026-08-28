#!/usr/bin/env python3
"""Option 2 WAN ISL ASNs from live Fabric status — never from a previous rebuild.

asn-pool reallocates underlayAutonomousSystem on every Fabric create.
Source of truth: Fabric.status.spineNodes[].underlayAutonomousSystem

  python3 eda-sync-wan-isl-asns.py
      print + validate live site spine ASNs
  python3 eda-sync-wan-isl-asns.py --rewrite /tmp/wan-isls-option2.yaml
      overwrite localInterfaceAS / remoteInterfaceAS in the YAML
  python3 eda-sync-wan-isl-asns.py --verify
      fail if live ISL CR specs do not match Fabric spine ASNs
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys

NS = "clab-3-site-bl-spine"
FABS = (("s1", "fabric-site-1"), ("s2", "fabric-site-2"), ("s3", "fabric-site-3"))
PREFIX = {
    "wan-s1-s2-": ("s1", "s2"),
    "wan-s1-s3-": ("s1", "s3"),
    "wan-s2-s3-": ("s2", "s3"),
}


def kubectl_json(*args: str) -> dict:
    raw = subprocess.check_output(["kubectl", "-n", NS, *args], text=True)
    return json.loads(raw)


def live_spine_asns() -> tuple[dict[str, int], list[tuple[str, str, int]]]:
    asns: dict[str, int] = {}
    detail: list[tuple[str, str, int]] = []
    for site, fab in FABS:
        d = kubectl_json("get", "fabric", fab, "-o", "json")
        spines = (d.get("status") or {}).get("spineNodes") or []
        if not spines:
            raise SystemExit(f"ERROR: {fab} has no status.spineNodes yet")
        site_asns: list[int] = []
        for sp in spines:
            a = sp.get("underlayAutonomousSystem")
            node = sp.get("node") or "?"
            if a is None:
                raise SystemExit(
                    f"ERROR: {fab} node {node} missing underlayAutonomousSystem"
                )
            a = int(a)
            site_asns.append(a)
            detail.append((site, node, a))
        if len(set(site_asns)) != 1:
            raise SystemExit(f"ERROR: {fab} spines have mixed ASNs {site_asns}")
        asns[site] = site_asns[0]
    if len(set(asns.values())) != 3:
        raise SystemExit(
            f"ERROR: site spine ASNs must all differ for WAN eBGP, got {asns}"
        )
    return asns, detail


def print_table(asns: dict[str, int], detail: list[tuple[str, str, int]]) -> None:
    print("live Fabric spine underlay ASNs (source of truth):")
    for site, node, a in detail:
        print(f"  {site} {node} {a}")
    print(
        "  WAN ISL pairs:"
        f" s1-s2 {asns['s1']}/{asns['s2']}"
        f"  s1-s3 {asns['s1']}/{asns['s3']}"
        f"  s2-s3 {asns['s2']}/{asns['s3']}"
    )


def rewrite(path: str, asns: dict[str, int]) -> None:
    p = pathlib.Path(path)
    docs = p.read_text().split("---\n")
    out: list[str] = []
    n = 0
    for doc in docs:
        m = re.search(r"(?m)^  name: (wan-\S+)", doc)
        if m:
            name = m.group(1)
            matched = False
            for prefix, (ls, rs) in PREFIX.items():
                if name.startswith(prefix):
                    las, ras = asns[ls], asns[rs]
                    doc = re.sub(r"localInterfaceAS: \d+", f"localInterfaceAS: {las}", doc)
                    doc = re.sub(r"remoteInterfaceAS: \d+", f"remoteInterfaceAS: {ras}", doc)
                    n += 1
                    matched = True
                    break
            if not matched:
                raise SystemExit(f"ERROR: unknown WAN ISL name {name}")
        out.append(doc)
    if n != 12:
        raise SystemExit(f"ERROR: expected 12 WAN ISLs rewritten, got {n}")
    p.write_text("---\n".join(out))
    print(f"rewrote {n} ISLs in {p}")


def verify(asns: dict[str, int]) -> None:
    items = kubectl_json(
        "get", "isl", "-l", "eda.nokia.com/isl=wan-interSwitch", "-o", "json"
    ).get("items") or []
    if len(items) != 12:
        raise SystemExit(f"ERROR: expected 12 WAN ISLs, got {len(items)}")
    bad: list[str] = []
    for it in items:
        name = it["metadata"]["name"]
        bgp = (it.get("spec") or {}).get("bgp") or {}
        las, ras = bgp.get("localInterfaceAS"), bgp.get("remoteInterfaceAS")
        expect = None
        for prefix, (ls, rs) in PREFIX.items():
            if name.startswith(prefix):
                expect = (asns[ls], asns[rs])
                break
        if expect is None:
            bad.append(f"{name}: unexpected name")
            continue
        try:
            got = (int(las), int(ras))
        except (TypeError, ValueError):
            bad.append(f"{name}: spec {las}/{ras} not integers")
            continue
        if got != expect:
            bad.append(f"{name}: spec {las}/{ras} != live {expect[0]}/{expect[1]}")
        else:
            print(f"  ok {name} {las}/{ras}")
    if bad:
        raise SystemExit("ERROR: WAN ISL ASN mismatch:\n  " + "\n  ".join(bad))
    print("all 12 WAN ISL specs match live Fabric spine ASNs")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rewrite", metavar="YAML")
    ap.add_argument("--verify", action="store_true")
    args = ap.parse_args()
    asns, detail = live_spine_asns()
    print_table(asns, detail)
    if args.rewrite:
        rewrite(args.rewrite, asns)
    if args.verify:
        verify(asns)


if __name__ == "__main__":
    main()
    sys.exit(0)
