# 3-site BL / spine

**Do not confuse** these **3-site fabric options 1–4** with Talos SRL **WAN IGP option 1 (OSPF+LDP) vs option 2 (ISIS+SR-ISIS)**. That switch lives in [`eda-dci-lab/docs/DCI-OPTIONS.md`](https://github.com/dtrichards01/eda-dci-lab/blob/main/docs/DCI-OPTIONS.md) (also the **use-case catalog** for all DCI labs).

| Fabric option | Overlay | L3 | L2 MH | Live |
|---------------|---------|----|-------|------|
| 1 | iBGP overlay | passed | — | snapshot |
| 2 | iBGP RR–RR | **passed** | **passed** | snapshot |
| 3 | eBGP, SROS **spine** | **failed** (NHS) | — | do not retry |
| **4** | eBGP, D5=`leaf`, SROS=`wan` BL | L3 passed | L2 A/A T1 yes; **local T4 no** (ASBR) | **yes** (`vnet-l2`) |

Each site: two 7220 IXR-D5 borderleafs + two SR-1 spines. Sites peer over a full 2×2 spine–spine mesh.

**Laptop:** `C:\Users\darrenri\Documents\eda-3-site-bl-spine`  
**Live CLAB (k0r4):** `/home/nokia/collapsed-bl-wan/` — do not deploy from Windows.  
**k0r4 topology file:** `clab-3-site-bl-spine-add-uplinks.yaml` (same content as the laptop live YAML below).

| File | Role |
|------|------|
| `clab/clab-3-site-bl-spine-add-uplinks-add-dual-homes-hosts.yaml` | **Live** CLAB: extra uplinks, `c3`+`c4`, dual-home c1/c3/c5 |
| `clab/clab-3-site-bl-spine.yaml` | Previous single-uplink / single-home snapshot |
| `clab/edge-mh-lags.yaml` | ESI LAG: c1/c5 AllActive LACP; c3 SingleActive Static. **Anycast VTEP** needs AllActive **LAG across two D5s** + MAC-VRF `vtep.mode: Anycast` (**SRL only**, not enabled live). Not a dual-homed host. Live Option 4 is **L2 `vnet-l2`** — `advertise-ifl-host-ad-routes` **not needed**. L3 IRB on those AllActive LAGs would need an **SRL** Configlet on the D5s (pattern: `eda-dci-lab/services/mh/anycast-macvrf-test/06-configlet-ifl-host-ad.yaml`), **not** the SROS spine Configlets in this repo. Canonical: `~/.cursor/skills/eda-dci/reference.md`. |
| `clab/fabric-option4-bl-wan.yaml` | **Live** Option 4: D5=`leaf`, SROS=`wan` borderleaf, eBGP UL+OL. **L3** fail matrix **passed**; this pass is **L2 `vnet-l2`** |
| `clab/vnet-l2-mh-3-site.yaml` | Stretched L2 BD `vnet-l2` (live this pass; `vnet-1` deleted) |
| `scripts/eda-label-option4-wan.sh` | Option 4 labels: D5 `leaf`, SR-1 `wan`, ISLs `wanEdge`/`wanCore` |
| `scripts/eda-apply-option4.sh` | Apply Option 4 from Option 2 or 3 (tears down site Fabrics + RR–RR, then `vnet-l2`) |
| `scripts/eda-restore-lags-then-option4-l2.sh` | Restore in-site MH LAGs, then Option 4 + `vnet-l2` |
| `scripts/eda-opt4-why-t4.sh` | Dump why local Type-4 is empty (eBGP ASBR vs iBGP RR) |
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
| `scripts/eda-fail-matrix-extra.sh` | Live-topology F0–F11 catalog (run on k0r4) |
| `docs/EDA-3-site-overlay-options-RFC.pptx` | **Master** briefing deck (hand-edited; hardware diagram on slide 3 is the master). Do **not** regenerate or overwrite. |
| `docs/3-site-bl-spine-fabric-and-failure.md` | Option 1 vs 2 vs 3 vs **4**; **RFC alignment table**; fail matrix on the **one** lab topology; Option 4 **L3 passed**; **L2 unicast A/A works**; local Type-4 DF does not (ASBR) |

Lab name / EDA namespace: `clab-3-site-bl-spine`. License: `/home/nokia/darren/license/license.key`.

## CLAB vs EDA

`clab deploy` only creates veths and Linux host bonds (c1/c5 `802.3ad`, c3 `active-backup`). ESI LAG, Fabric, and VNET are applied **after** `clab-connector integrate`. LACP has no partner until the LAG CRs exist.

**After k0r4/host reboot:** TargetNode Ready is management only. If fabrics/interfaces stay Down, missing dataplane veths — reconcile `sudo clab deploy -t /home/nokia/collapsed-bl-wan/clab-3-site-bl-spine-add-uplinks.yaml` (`--dry-run` first; **no `--reconfigure`**). Do not `ip link set e1-*-0 up`. gNMI/edaboot: `recover-clab-sros-pe.sh --eda-instance talos -n clab-3-site-bl-spine`.

## Replace topology

`clab-connector remove` **deletes the namespace** (Fabric, VNET, LAG CRs go with it). Then:

1. `clab destroy`
2. Remove directory `clab-3-site-bl-spine`
3. `clab deploy` extra-uplink YAML
4. `clab-connector integrate`
5. Copy `clab/*.yaml` to `/tmp` on k0r4 and run `scripts/eda-apply-after-integrate.sh`
6. `scripts/eda-f0-baseline.sh`

Do not use LACP on client-3 (non-DF hash black-hole). Single-active = Static LAG + host active-backup.

**Live (2026-08-28):** Option 4 Fabric `fabric-option4-bl-wan` — D5 `leaf`, SROS `wan` borderleafs, eBGP UL+OL, **no Configlet**. Service is **L2 `vnet-l2`** (`vnet-1` deleted). L2 ping 172.16.100.{1,3,5} **0% loss**. Type-1 aliasing **works** (EVI RT + `inter-as-vpn`). Local Type-4 is **missing** on the D5s: SROS eBGP ASBR does not re-advertise ES-import RT (same boxes **did** reflect T4 as Option 2 iBGP RRs). Briefing: slides **35** (L2 A/A) and **36** (T4/ASBR). Native ungrouped option diagrams on slides **11/13/15/17**.

**L3 fail matrix (2026-08-26):** still the last **IRB/Type-5** pass. F0 all OK, same ping outcomes as Option 1/2. That suite is not stretched L2 / ESI Type-4.

**F0 on Option 3 (snapshot, eBGP overlay + Configlets, SROS as spine):** local GW and same-site OK; **all cross-site FAIL**. Fail matrix did **not** pass. Instance `inter-as-vpn` is already true from the Fabric template; extra Configlets do not keep the D5 VTEP.

**Fail matrix (Option 1/2/4):** extra uplinks absorb the old two-cable F2 (all nine OK). Isolating leaf-1 with the LAG member still up: c1 still ECMP onto that leaf. Shut edge `e1-5` until the leaf rejoins (F2iso-edge all OK), then restore the member. F9/F10 OK. Comparison table is in the failure doc.
