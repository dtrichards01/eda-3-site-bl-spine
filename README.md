# 3-site BL / spine

Three DC sites interconnected at the **spine layer** (not a NetBox lab).

Each site: two 7220 IXR-D5 borderleafs + two SR-1 spines. Sites peer over a full 2×2 spine–spine mesh.

**Laptop:** `C:\Users\darrenri\Documents\eda-3-site-bl-spine`  
**Live CLAB (k0r4):** `/home/nokia/collapsed-bl-wan/` — do not deploy from Windows.  
**k0r4 topology file:** `clab-3-site-bl-spine-add-uplinks.yaml` (same content as the laptop live YAML below).

| File | Role |
|------|------|
| `clab/clab-3-site-bl-spine-add-uplinks-add-dual-homes-hosts.yaml` | **Live** CLAB: extra uplinks, `c3`+`c4`, dual-home c1/c3/c5 |
| `clab/clab-3-site-bl-spine.yaml` | Previous single-uplink / single-home snapshot |
| `clab/edge-mh-lags.yaml` | ESI LAG: c1/c5 AllActive LACP; c3 SingleActive Static |
| `clab/fabric-option4-bl-wan.yaml` | **Live** Option 4: D5=`leaf`, SROS=`wan` borderleaf, eBGP UL+OL. Fail matrix **passed** |
| `scripts/eda-label-option4-wan.sh` | Option 4 labels: D5 `leaf`, SR-1 `wan`, ISLs `wanEdge`/`wanCore` |
| `scripts/eda-apply-option4.sh` | Apply Option 4 from Option 3 |
| `scripts/eda-label-option3-spine.sh` | Clos labels: D5 `borderleaf`, SR-1 `spine`, ISLs `interSwitch` |
| `scripts/eda-apply-option3.sh` | Apply Option 3 from Option 4 (Fabric only; no Configlet) |
| `scripts/eda-apply-option3-rr-vpn-fwd.sh` | Apply `rr-vpn-forwarding` Configlet (MD-CLI name, not `enable-`) |
| `scripts/eda-apply-option3-def-encap.sh` | Apply `def-recv-evpn-encap vxlan` Configlet |
| `clab/fabric-3-site-bl-spine-ebgp-ol.yaml` | Option 3: one Fabric eBGP UL+OL, SROS as **spine** |
| `clab/configlet-sros-evpn-inter-as-vpn.yaml` | Redundant: EDA eBGP-OL spine template already sets `inter-as-vpn true` |
| `clab/configlet-sros-evpn-rr-vpn-fwd.yaml` | Instance `rr-vpn-forwarding true` (classic CLI name is invalid JSON) |
| `clab/configlet-sros-evpn-def-encap-vxlan.yaml` | Instance `def-recv-evpn-encap vxlan` (default is **mpls**) |
| `clab/configlet-sros-evpn-nh-unchanged.yaml` | Group `next-hop-unchanged evpn` + `third-party-nexthop` — did **not** keep VTEP |
| `clab/fabrics-option2-per-site.yaml` | Option 2 snapshot: three site Fabrics (no 4th Fabric) |
| `clab/wan-isls-option2.yaml` | Option 2 WAN eBGP ISLs (`isl=wan-interSwitch`) |
| `clab/wan-bgp-group-option2.yaml` | Option 2 WAN eBGP group |
| `clab/wan-bgp-policies-option2.yaml` | Option 2 WAN accept-all (system /32s) |
| `clab/wan-rr-rr-ibgp-option2.yaml` | Option 2 spine–spine iBGP EVPN RR–RR |
| `clab/fabric-3-site-bl-spine.yaml` | Option 1 snapshot (one Fabric iBGP overlay) |
| `scripts/eda-apply-ebgp-ol-configlet.sh` | Tear down Option 2 → eBGP OL Fabric + Configlet |
| `clab/vnet-1-3-site-bl-spine.yaml` | L3 VNET `vnet-1`. **Degraded** with A/S LAG is a known EDA issue (fix 26.8.1); F0 still OK |
| `scripts/eda-apply-after-integrate.sh` | Post-integrate: roles, Fabric, LAG, VNET (run on k0r4) |
| `scripts/eda-label-wan-interswitch.sh` | Tag WAN TopoLinks/interfaces `isl=wan-interSwitch` (ID only) |
| `scripts/eda-fail-matrix-extra.sh` | Topology B F0–F11 catalog (run on k0r4) |
| `docs/3-site-bl-spine-fabric-and-failure.md` | Option 1 vs 2 vs 3 vs **4**; Topology A + B catalogs; Option 4 fail matrix **passed** |

Lab name / EDA namespace: `clab-3-site-bl-spine`. License: `/home/nokia/darren/license/license.key`.

## CLAB vs EDA

`clab deploy` only creates veths and Linux host bonds (c1/c5 `802.3ad`, c3 `active-backup`). ESI LAG, Fabric, and VNET are applied **after** `clab-connector integrate`. LACP has no partner until the LAG CRs exist.

## Replace topology

`clab-connector remove` **deletes the namespace** (Fabric, VNET, LAG CRs go with it). Then:

1. `clab destroy`
2. Remove directory `clab-3-site-bl-spine`
3. `clab deploy` extra-uplink YAML
4. `clab-connector integrate`
5. Copy `clab/*.yaml` to `/tmp` on k0r4 and run `scripts/eda-apply-after-integrate.sh`
6. `scripts/eda-f0-baseline.sh`

Do not use LACP on client-3 (non-DF hash black-hole). Single-active = Static LAG + host active-backup.

**Live (2026-08-26 17:08):** Option 4 Fabric `fabric-option4-bl-wan` — D5 `leaf`, SROS `wan` borderleafs, eBGP UL+OL, **no Configlet**. Type-5 NH = D5 VTEP. F0 all OK. Fail matrix **passed**.

**F0 on Option 4 (live, eBGP overlay, SROS as borderleaf):** all local GW, same-site, and cross-site pings **OK**. Fail matrix 2026-08-26 **passed** (same Topo B outcomes as Option 1/2). Re-applied 17:08 after Option 3 Configlet trial; matrix 17:11–17:25 passed again.

**F0 on Option 3 (snapshot, eBGP overlay + Configlets, SROS as spine):** local GW and same-site OK; **all cross-site FAIL**. Fail matrix did **not** pass. Instance `inter-as-vpn` is already true from the Fabric template; extra Configlets do not keep the D5 VTEP.

**Topology B catalog (Option 1/2/4):** extra uplinks absorb the old two-cable F2 (all nine OK). Isolating leaf-1 with the LAG member still up: c1 still ECMP onto that leaf. Shut edge `e1-5` until the leaf rejoins (F2iso-edge all OK), then restore the member. F9/F10 OK. Comparison table is in the failure doc.
