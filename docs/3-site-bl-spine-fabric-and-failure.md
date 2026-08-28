# 3-site BL/spine: one Fabric vs three, eBGP vs iBGP overlay

Lab: `clab-3-site-bl-spine` on k0r4. Six 7220 D5 borderleafs, six SR-1 spines (two per site), spine–spine ISLs inside each site and a full 2×2 WAN mesh between every site pair. L3 VNET `vnet-1` (per-site anycast IRB).

**Live overlay (2026-08-28):** Option 4 — one Fabric `fabric-option4-bl-wan`, **eBGP UL + eBGP OL**, D5s = `role=leaf`, SROS = `role=wan` as **borderleafs**. Service this pass is **L2 `vnet-l2`** (`vnet-1` deleted). L2 ping 172.16.100.{1,3,5} **0% loss**. Type-1 aliasing **works**; local Type-4 DF does **not** (eBGP ASBR does not re-advertise ES-import RT). **L3** fail matrix **passed** 2026-08-26 (Type-5 NH = D5 VTEP). Option 3 (SROS as spine + Configlets) did not pass. Option 1/2 are iBGP-overlay snapshots.

**One lab topology.** Overlay options 1–5 reuse these cables; they are not alternate wirings. A previous single-uplink / single-home snapshot is archived in § [Previous single-uplink snapshot (not in use)](#previous-single-uplink-snapshot-not-in-use) — not a competing design.

| | **Previous snapshot** (not in use) | **Lab topology** (live; [section](#lab-topology--extra-uplinks--esi-lag)) |
|--|-------------------------------------|--------------------------------------------------------------------------|
| Leaf–spine | One link per D5 to each local spine (`e1-1`, `e1-2`) | Two links per D5 to each local spine (`e1-1`+`e1-3`, `e1-2`+`e1-4`) |
| Intra-site ISL | `c3` only | `c3` + `c4` |
| WAN | 2×2 (unchanged) | 2×2 (unchanged) |
| Hosts | Single-home on D5 `e1-5` | c1/c5 AllActive LACP; c3 SingleActive static + host active-backup; c2/c4/c6 single-home |
| Failure table | 2026-08-26 BFD retest (Option 1) | 2026-08-26 extra-uplink retest (Option 1 then **Option 2**) |

**CLAB replace (2026-08-26):** extra uplinks + ESI LAG dual-home. `clab-connector remove` **deletes the namespace**. Then destroy → rm CLAB dir → deploy → `integrate` → Fabric → LAG CRs (`edge-mh-lags.yaml`) → VNET.

EDA allocates **one ASN per leaf** and **one shared ASN for all spines** when the Fabric has a `spines:` selector (Option 1/3). **Option 4 has no spines:** SROS are borderleafs, so each SR-1 gets its **own** ASN (live: 101 / 102 / 105 / 106 / 109 / 110). BL–BL ISLs are true eBGP.

## Why an AS-path loop is not the underlay problem

The textbook loop is: eBGP speaker prepends its ASN, the next hop has the **same** ASN, loop-detect drops the route. That is what people expect on spine–spine ISLs when every spine is AS 101.

What actually happens in this Fabric:

1. **Leaf–spine is real eBGP.** Different ASNs (leaf 100 vs spine 101). The leaf only peers its **local** spines. On a D5 the path to a remote VTEP is `[101, remote-leaf-ASN]` — **101 appears once**.
2. **Spine–spine is same-AS BGP.** Both ends are 101, so the session is iBGP behaviour: **no AS prepend** toward the other spine. Loop-detect never sees a second 101. That is why a single shared spine ASN **enables** inter-site underlay on these ISLs rather than breaking it.
3. `allowMultipleAS` on the Fabric is ECMP, **not** `allowas-in`. We did not need `allowas-in` for underlay IPv4.

A loop **would** matter if spine–spine were true eBGP **and** prepended 101 toward another 101 speaker (or if a route traversed a site’s spine AS twice after unique per-site spine ASNs in a triangle). That is not this allocation.

Per-site spine ASNs (three fabrics, or custom alloc) also avoid a loop — the ISL ASes differ — but they are not required for underlay reachability with one Fabric and a shared spine ASN.

## eBGP underlay + eBGP overlay (one Fabric)

EDA puts EVPN on the **same unnumbered ISL eBGP sessions** as IPv4/IPv6. Overlay peer-AS is the underlay peer-AS (101 on leaf–spine, 101↔101 on spine–spine).

| What worked | What broke |
|-------------|------------|
| Underlay IPv4 to remote system IPs (no AS-path drop) | Type-5 **next-hop rewritten to a spine** (`11.0.0.x` of an SR-1) |
| Same-site client ↔ GW / client ↔ client (local BD) | Cross-site VNET: spines are not in `vnet-1`, so a spine NH is unusable |

There is no Fabric knob for next-hop-unchanged on that derived eBGP EVPN. The AS-path was a red herring; **NH rewrite** was the overlay bug.

**SRL vs SROS (why it looked like an EDA Fabric bug):** EVPN eBGP next-hop is **not the same default** on the two NOSes. This lab is mixed: D5 **SRL** leaves + SR-1 **SROS** spines.

| | **SRL (D5 leaf)** | **SROS (SR-1 spine)** |
|--|-------------------|------------------------|
| EVPN eBGP next-hop default | Optimized **not** to reset NH to self (VTEP can stay) | **Enforces next-hop-self** on eBGP unless overridden per **family evpn** or `keep-next-hop` |
| Disable NHS for EVPN | `afi-safi evpn next-hop-self false` (or omit `nhsrr-evpn`) | MD-CLI `family evpn { next-hop-self false }` **or** export policy `keep-next-hop` |
| What we saw | Leaf advertised Type-5 with NH = **D5 VTEP** | Spine rewrote NH to **itself** (`11.0.0.x`) when advertising eBGP EVPN |

So the one-Fabric eBGP overlay failure was **SROS NHS on EVPN**, not “eBGP cannot carry VTEP.” Same-site GW still worked (local BD); cross-site died because the spine is not in `vnet-1`.

**EDA cannot express that SROS override in Policy/BGP CRs:**

1. `DefaultBGPPeer` / `DefaultBGPGroup` `nextHopSelf` is **one bit for IPv4 + IPv6 + EVPN**. Neighbor-level `false` is **BGP #12**.
2. Policy `action.bgp.nextHop.type` enum is only **`Self` / `PeerIP` / `FixedIP`**. There is **no** `Unchanged` / `keep-next-hop`.
3. Fabric `overlayProtocol.protocol: EBGP` still has no per-AFI next-hop-unchanged.
4. Policy-statement **`keep-next-hop` does not exist on SR OS 26.3.R1** (`Unknown element`). Action `next-hop` keywords are only **`self` / `peer-address`**. `family evpn` is a **boolean**, not a container with `next-hop-self`.

**Option 3 (snapshot, 2026-08-26 evening):** SROS as spines, shared ASN 101. EDA eBGP-OL template already sets instance **`inter-as-vpn true`**. Extra Configlets (`rr-vpn-forwarding`, `def-recv-evpn-encap vxlan`, group `next-hop-unchanged evpn` + `third-party-nexthop`) all applied on-box. Type-5 NH stayed the **spine** (`11.0.0.2`); origin on leaf-3 is VTEP **`11.0.0.9`**. F0 cross-site FAIL. EDA Policy CR **cannot** express keep-NH. See § **Option 3 Configlet trial**.

**Option 4 (live, 2026-08-26 17:08):** same eBGP UL+OL, **no Configlet**. SROS as Fabric **borderleafs** (`role=wan`) instead of spines. Unique ASN per SR-1; Type-5 NH = **D5 VTEP** (`11.0.0.3` = leaf-3). F0 and fail matrix **passed** (retest). See § **Option 4** and § **Option 4 fail-matrix retest**.

**Why the role change works:** spine role → shared ASN + EDA spine EVPN template (NHS). Borderleaf role → unique ASN + overlay-PE template; SROS forwards Type-5 with the originating VTEP. Do **not** add a 4th Fabric.

## eBGP underlay + iBGP overlay (one Fabric) — Option 1 snapshot

ISL eBGP carries **IPv4/IPv6 only**. EVPN is iBGP AS **65500** to **system IPs**, spines as RRs (`clusterID 10.0.0.1`), D5s as clients.

Type-5 next-hop is the **D5 VTEP**. Cross-site VNET works (after client `172.16.0.0/16 via <IRB>` and `hostRoutePopulate.evpn.populate: false`).

Stock Fabric `rrNodeSelectors` + `rrClientNodeSelectors` peer **every** selected client to **every** selected RR. This lab cannot do “RR = local spine pair only” in one CR. That needs **three Fabrics** (then RR-RR or a DCI overlay between sites).

## One Fabric vs three

| | **One Fabric** (this lab) | **Three Fabrics** (one per site) |
|--|---------------------------|----------------------------------|
| EDA object | Single Clos-style Fabric | Three independent Clos, then stitch |
| Spine ASN | All six share **101** | Each site can have its own spine ASN |
| Underlay across sites | Spine–spine ISLs in the same Fabric; same-AS BGP, no loop | ISLs are **not** in-fabric ISLs — need a WAN/DCI underlay or a fourth interconnect Fabric |
| Overlay across sites | iBGP 65500 to all spines as RRs (extra sessions, but one EVPN domain) | Local iBGP/RR per site; **no** automatic Type-5 between sites |
| Cross-site L3 VNET | One `VirtualNetwork` / one L3 VNI | Still one `vnet-1` via EVPN RR–RR. **No RIC** (design choice) |
| Failure domain | One control-plane (one overlay AS, one RR cluster) | Blast radius per site; more objects to operate |
| “Local RR only” | Not available in one CR | Natural: each Fabric’s spines RR only local leaves |
| Operational cost | Simple apply; EDA-native | More YAML (3 Fabrics + WAN underlay + RR–RR peers); no RIC |

## Overlay options (iBGP)

Canonical **Option 1 vs Option 2** difference table. Same lab cables for both.

| | **Option 1** (snapshot) | **Option 2** (snapshot) |
|--|-------------------------|-------------------------|
| Status | One Fabric, eBGP UL + iBGP OL. YAML kept. Fail matrix passed on this topology. | Three Fabrics, local RR, WAN eBGP UL + RR–RR iBGP EVPN. Applied then superseded by Option 3. Fail matrix passed same day on this topology. |
| Fabric CRs | One `3-site-bl-spine` | Three: `fabric-site-1/2/3`. **No 4th Fabric** |
| YAML | `clab/fabric-3-site-bl-spine.yaml` | `clab/fabrics-option2-per-site.yaml` + `wan-isls-option2.yaml` + `wan-bgp-group-option2.yaml` + `wan-bgp-policies-option2.yaml` + `wan-rr-rr-ibgp-option2.yaml` |
| Leaf iBGP | Every D5 ↔ **all six** spines (EDA stock mesh) | Every D5 ↔ **local spine pair only** (count = **2**) |
| Who teaches the leaf Type-5 | All six RRs; **best-path may pick a remote RR** (oldest / lowest peer IP) | **Local RRs only.** Remotes reach those RRs over spine–spine iBGP EVPN |
| Cluster ID | One (`10.0.0.1`) on all six RRs | Per site: `10.0.0.1` / `.2` / `.3` (else RR–RR cluster-list drops) |
| Spine underlay ASN | All six share **101** | Site-1 **105**, site-2 **101**, site-3 **103** |
| Cross-site underlay | In-fabric WAN ISLs (same Fabric, same-AS BGP on WAN) | Standalone ISLs labeled `eda.nokia.com/isl=wan-interSwitch`. Site Fabrics do **not** select that label. eBGP 105↔101↔103 + accept-all policies so system `/32`s leak |
| Cross-site overlay | Automatic (one EVPN domain, leaf–remote-RR sessions) | Explicit RR–RR DefaultBGPPeers (`client: false`, no `clusterID`, omit `nextHopSelf` — SROS BGP #12). Leaves never peer remote RRs |
| VNET / RIC | One `vnet-1`. No RIC | Same one `vnet-1` via EVPN RR–RR. **No DCI / RIC** (design choice) |
| Type-5 next-hop | D5 VTEP | D5 VTEP (unchanged) |
| Dataplane fail matrix | F0–F11 / F2iso-edge as catalogued | **Same outcomes** (2026-08-26 retest). Isolate/AllActive is the host LAG, not which RR the leaf peers |
| Failure domain | Remote RR flap can churn **every** leaf | Kill a remote spine: local leaves have no session to lose |
| `vnet-1` CR | Degraded (A/S LAG; EDA **26.8.1**) | Same known issue; F0 still OK |

**Option 1, 2, and 3 are snapshots.** Live is **Option 4**. Do not add a WAN Fabric. `eda-apply-after-integrate.sh` still applies Option 1 — do not run it against this cluster unless you want that snapshot.

## RFC alignment (Options 1–4)

Hardware: three sites, two D5s + two SR-1s each. Cables: leaf–spine, intra-site `c3`/`c4`, WAN 2×2 on the SR-1s. Overlay is **EVPN-VXLAN** (`vnet-1`), not RFC 7348 flood-and-learn.

**RFC one-liners**

| RFC | What it specifies | What “align” means here |
|-----|-------------------|-------------------------|
| **RFC 7348** | VXLAN **encapsulation** (VNI, outer UDP/IP). Control plane in that RFC is **flood-and-learn** (underlay multicast + data-plane MAC learning) | Encap used; BUM/MAC discovery is **EVPN**, not flood-and-learn |
| **RFC 7432** | EVPN: originating **PE** is BGP next-hop; typical overlay **iBGP + RR** | Type-5 NH = D5 VTEP; spines RR (or equivalent) without NHS |
| **RFC 8365** | EVPN as VXLAN overlay. NVEs at the **edge**. Inter-AS **Option B ASBR next-hop-self** breaks mass-withdraw / PE identity | D5s are NVEs; spines are not EVPN next-hops |
| **RFC 9014** | Interconnect **separate** DCs with **GWs**, not by stretching one Clos or Option B ASBRs | Three sites = three fabrics (or GWs on WAN); not one EVPN domain with spines as ASBRs |
| **RFC 9469** | Clos: every **leaf** to a **spine** layer; underlay IP fabric; NVEs on leaves; overlay independent of underlay | D5 = leaf/NVE; SROS = IP spine; no requirement for spine–spine WAN |
| **RFC 7938** | eBGP **underlay** in **one** DC Clos: **one ASN for all Tier-1 spines**, unique ASN per ToR. Stops **path hunting**. Assumes **no spine–spine** links | Shared spine ASN; unique D5 ASN. WAN/`c3`/`c4` already depart from “spines do not peer” |

Legend: **Align** = matches the RFC’s model. **Partial** = same idea, topology or role differs. **No** = contradicts a stated rule or anti-pattern.

| | **Option 1** (one Fabric, eBGP UL + **iBGP** OL, SROS=`spine`) | **Option 2** (three Fabrics, WAN eBGP UL + **RR–RR iBGP** EVPN) | **Option 3** (one Fabric, eBGP UL+OL, SROS=`spine`, shared ASN) | **Option 4** (one Fabric, eBGP UL+OL, SROS=`borderleaf`, unique ASN) |
|--|--|--|--|--|
| Lab status | Snapshot, fail matrix **passed** | Snapshot, fail matrix **passed** | Snapshot, fail matrix **did not pass** | **Live**. **L3** fail matrix **passed**. **L2** unicast A/A **works** (T1); local T4 DF **missing** (ASBR) |
| EDA roles | D5 `borderleaf`, SR-1 `spine` | Same per site | Same as Option 1 | D5 `leaf`, SR-1 `wan` / Fabric **borderleaf**; **no** `spines:` |
| Type-5 NH | D5 VTEP | D5 VTEP | **Spine** (SROS NHS) | D5 VTEP |
| **RFC 7348** | **Partial** — VXLAN encap; EVPN control plane (not flood-and-learn). Same for all four | Same | Same | Same |
| **RFC 7432** | **Align** — iBGP EVPN, spines as RR, NH = originating PE (D5) | **Align** — iBGP EVPN in-site and RR–RR; NH = D5 | **No** — eBGP overlay; NH rewritten off the PE onto the spine | **Partial** — NH = PE (good); overlay is eBGP, no RR (not the 7432 iBGP+RR pattern) |
| **RFC 8365** | **Align** — NVEs on D5s; spines not in `vnet-1`; iBGP so no Option B NHS | **Align** — WAN is underlay eBGP + overlay iBGP, not EVPN ASBR NHS | **No** — SROS spine is an EVPN ASBR with NHS (RFC 8365 §10.2 anti-pattern) | **Partial** — NH kept (not Option B NHS); SROS is a GW/ASBR role, not a Clos spine |
| **RFC 9014** | **No** — one EVPN domain across three sites (stretched fabric), not DC interconnect via GWs | **Partial** — three DCs / three Fabrics (9014-shaped); interconnect is RR–RR iBGP EVPN, not tenant GWs / RFC 9014 GW procedures | **No** — one fabric; spines as Option B-style transit, not GWs | **Partial** — closest to **GW/ASBR** interconnect (unique ASN, BL role); GWs are also the WAN core, not dedicated DCI GWs |
| **RFC 9469** | **Partial** — D5s are NVEs, SROS are spines; extra spine–spine WAN/`c3`/`c4` is not a textbook Clos | **Align** (best) — per-site Clos; WAN is interconnect, not a third Clos stage | **No** — spines become overlay next-hops; Clos spines should be underlay IP only | **Partial** — D5 = leaf/NVE (good); **no spine tier**; leaf–BL Clos, not leaf–spine |
| **RFC 7938** | **Partial** — unique D5 ASN, **one spine ASN for all six** (7938 Tier-1 rule); **No** on topology: spine–spine WAN/`c3`/`c4` (7938 assumes spines do not peer). Overlay iBGP is out of 7938’s scope (underlay-only RFC) | **Partial** — unique D5 ASN; **one spine ASN per site** (7938-like inside the pod; not one ASN for all Tier-1 in the universe). WAN eBGP between site spine ASNs is DCI, not 7938 Clos | **Partial** (underlay ASN only) — same shared spine ASN as Option 1. **No** for overlay (7938 is not EVPN). Spine–spine still Internal | **No** — no shared Tier-1 ASN; every SR-1 has its own ASN. That is GW numbering, the opposite of 7938 spines |

### Where each option does not align (why)

**All four vs RFC 7348 flood-and-learn:** None of them use it. Unknown unicast/BUM is not flooded on an underlay multicast tree for MAC learning. EDA EVPN advertises Type-2/Type-5; the underlay only routes to the VTEP `/32`. That is **intentional** (RFC 8365/9469). Alignment on 7348 is **encapsulation only**.

**Option 1 vs RFC 9014:** Three locations are one Fabric, one overlay AS, every D5 peers all six RRs. RFC 9014 is how you **join separate DCs**. Option 1 is a **stretched Clos overlay**. It still matches 7432/8365 for EVPN next-hop. Spine–spine cables also break the 7938 “spines do not peer” assumption; shared ASN then makes those sessions Internal (which is how underlay crosses sites without an AS-path drop).

**Option 2 vs RFC 9014 / 7938:** Best **multi-DC Clos** of the four (per-site fabric, local RR, WAN as interconnect). It is **not** a full RFC 9014 GW (no tenant GW MAC-VRF, no IRB at the DCI box). Per-site spine ASN is the right **pod** reading of 7938, not “one ASN for every spine on the planet.” WAN mesh + different site ASNs is eBGP DCI; path hunting is contained **inside** a site by the shared site spine ASN.

**Option 3 vs 7432 / 8365 / 9469:** This is the misaligned design. RFC Clos spines are **not** EVPN PEs. RFC 8365 §10.2: an ASBR that **rewrites EVPN next-hop to itself** loses the originating PE (here: D5 VTEP). Lab result: Type-5 NH = spine `11.0.0.2`, spines not in `vnet-1`, cross-site FAIL. Shared spine ASN still matches 7938 **underlay** numbering; that RFC never asked spines to carry eBGP EVPN.

**Option 4 vs RFC 7938 / 9469:** Works in the lab **for L3** because SR-1s are **not** Clos spines (unique ASN, borderleaf/GW template, eBGP overlay, VTEP kept). That **fights 7938** on purpose: unique ASN on the former spine layer **allows** paths through other SR-1s (weaker path-hunting control) and is how you number **GWs**, not Tier-1. RFC 9469’s spine layer is missing; D5–SR-1 is leaf–borderleaf. Unique ASN here is **not** SRL-style keep-NH (shared AS + EVPN NHS off); it is a different session/role model.

**Option 4 L3 vs L2 (updated 2026-08-28):** The 2026-08-26 fail matrix is **L3** (`vnet-1` IRB unicast, Type-5 NH = D5 VTEP). A later **L2** pass (`vnet-l2`, in-site AllActive ESI) showed: remotes **do** install Type-1 for all three ESIs (`inter-as-vpn` re-advertises **EVI-RT** routes: T1/T2/T3). D5 Type-4 tables are **empty**. SROS BL RIB **has** both local PEs’ ES routes; the eBGP ASBR does **not** re-advertise **ES-import RT** to other EVPN neighbors (local pair or WAN). Same SR-1s **did** reflect Type-4 as Option 2 iBGP RRs. Cause is session role (ASBR vs RR), not “SROS cannot do Type-4” and not the EDA `spine` vs `borderleaf` name by itself. Relabeling `spine` while overlay stays eBGP (Option 3) is still an ASBR hop. Complete MH CP (local DF Type-4): Option **1** or **2**.

**Closest RFC-shaped use of this hardware:** Option **2** (three Clos pods + interconnect) or Option **1** (one EVPN domain, iBGP, VTEP next-hop) — these also carry Type-1/4 for L2 MH. Option **4** is the RFC **9014/8365 GW** pattern for **L3** eBGP overlay. Option **3** is the one the EVPN RFCs warn against.

### Option 3 — one Fabric, eBGP UL + eBGP OL + Configlet (snapshot)

| | **Option 3** (snapshot) |
|--|---------------------|
| Status | One Fabric `3-site-bl-spine`. EVPN on the same unnumbered eBGP ISL sessions. **Fail matrix did not pass** (F0 cross-site). |
| YAML | `clab/fabric-3-site-bl-spine-ebgp-ol.yaml` + Configlets below |
| Underlay | eBGP, BFD, unnumbered IPv6. All spines ASN **101**. Leaf–spine External; spine–spine same-AS **Internal** |
| Overlay | eBGP EVPN (`overlayProtocol.protocol: EBGP`, group `bgpgroup-ebgp-3-site-bl-spine`, `l2VPNEVPN: true`). No iBGP RR. No Policy CR for keep-NH |
| Type-5 next-hop | **Spine** `11.0.0.2`. Originating leaf-3 advertises VTEP **`11.0.0.9`**. Cross-site VNET unusable |
| Dataplane fail matrix | **Did not pass.** Local same-site OK; every cross-site check FAIL at F0. See § **Option 3 fail-matrix retest** |
| vs multi-fabric eBGP UL/OL | **Not this.** Option 3 is still **one** Fabric. Three-Fabric eBGP overlay was never applied |

### Option 3 Configlet trial (2026-08-26 evening)

Scientific order. On-box dumps after each step. ISL export policy accepts EVPN Type-5 with **no** next-hop action (not the rewrite source).

| Step | What | On-box | Type-5 NH on leaf-1 | F0 |
|------|------|--------|---------------------|----|
| 0 | Fabric only, no Configlet | Instance **`inter-as-vpn true`** already (EDA eBGP-OL spine template). SRL leaf also `afi-safi evpn evpn inter-as-vpn true` | **Spine** `11.0.0.2` | local OK, cross FAIL |
| 1 | Configlet `enable-rr-vpn-forwarding` | **Failed** txn 980: schema has no leaf `enable-rr-vpn-forwarding`. MD-CLI name is **`rr-vpn-forwarding`**. Classic CLI name is `Unknown element` | unchanged | unchanged |
| 2 | Configlet `rr-vpn-forwarding: true` | Applied (endpoints = all six spines). `rr-vpn-forwarding true` + `inter-as-vpn true` | **Spine** | cross FAIL |
| 3 | Configlet `def-recv-evpn-encap: vxlan` | Applied. Default was **mpls**. Info shows `def-recv-evpn-encap vxlan`. Routes refreshed | **Spine** | cross FAIL |
| 4 | Group Configlet `next-hop-unchanged { evpn true }` + `third-party-nexthop true` on top of 2+3 | Applied. Group info confirms both | **Spine** | cross FAIL |

Nokia: with `inter-as-vpn` / `rr-vpn-forwarding`, EVPN-MPLS is NHS+label-swap; EVPN-VXLAN is re-advertised without changing next-hop. This lab is VXLAN. Even after forcing `def-recv-evpn-encap vxlan`, SROS **spine-role** still rewrites Type-5 NH to self.

**Do not retry** those knobs as the Option 3 fix. Working eBGP UL/OL is **Option 4** (borderleaf role + unique ASN per SROS). Configlet JSON must use MD-CLI leaf names (`rr-vpn-forwarding`, not `enable-rr-vpn-forwarding`).

### Option 3b — force site-spine BGP to eBGP? (not built)

Question: keep SROS as Fabric **spines**, but make **site-to-site spine peering eBGP** (today all six share ASN **101**, so spine–spine is Internal). Would that let `inter-as-vpn` keep the D5 VTEP?

**Would it likely fix NH? Unlikely.** The rewrite already happens on sessions that **are** eBGP.

- Leaf–spine is already External (leaf ASN 100 vs spine 101). Type-5 left leaf-3 as VTEP `11.0.0.9` and arrived on leaf-1 as spine `11.0.0.2` with path `[101, 103]`.
- The destination leaf’s session to its local spine is also eBGP. `inter-as-vpn true` was already on the spines. Configlets did not keep NH on those hops.
- Making WAN spine–spine eBGP does not change those leaf↔spine eBGP hops. Option 4 kept VTEP because the SR-1 was a **borderleaf ASBR** (unique ASN **and** overlay-PE template), not because SROS–SROS became External in isolation.

**Is it possible in EDA?**

| Approach | What you get | Possible? |
|----------|----------------|-----------|
| One Fabric, stock `spines:` | One ASN for **all** spines (`{fabric}-spine`). Spine–spine stays Internal. | **No** Fabric CR knob |
| Gated Fabrics app (Talos swap) | Unique ASN per **SROS** spine when overlay is EBGP (`{fabric}-spine-{node}`). SRL spines and iBGP overlay keep shared ASN | **Yes**, surgical. Same ASN model as Option 4 while remaining `role=spine`. Unproven for NH |
| Three Fabrics (Option 2 split) | One spine ASN **per site**. Intra-site `c3`/`c4` still Internal. Inter-site WAN ISLs are eBGP | **Yes** for WAN eBGP underlay. Intra-site pair still Internal |
| Unique ASN via Configlet `local-as` | Fights Fabric-derived `allowed-peer-as` | **Do not** |
| Drop spine role (Option 4) | Unique ASN per SROS, all SROS–SROS External | **Done.** Working eBGP overlay |

Gogs `eda/apps` branch `app/fabrics.eda.nokia.com`: `fabrics/intents/fabric/bgp.py` `get_AS_for_node`. DefaultRouter eBGP-OL already sets `l2VPNEVPN.interASVPN: true` on **every** role — do not retune that. Do not add `next-hop-unchanged` to the SROS group renderer (Configlet already applied it). Gate: `node_os == sros` **and** `overlayProtocol == EBGP`. Typical SRL-spine Clos is untouched.

Proof: private-catalog Fabrics on Talos (swappable with stock), Option 3 Fabric, measure Type-5 NH on a far D5 **before** a fail matrix. Expectation is still that local spine may NHS toward its D5s; unique ASN is the test, not a promised fix.

Do **not** add a 4th Fabric. Do not Configlet `local-as` against a live Fabric.

### Option 4 — leaf + SROS-as-borderleaf, eBGP UL + eBGP OL (live)

Third-party pattern: no `spines:` in the Fabric. SRL = `leaf`, SROS = `borderleaf` (`role=wan`). ISL labels `wanEdge` (leaf–SROS) and `wanCore` (SROS–SROS, intra-site `c3`/`c4` + WAN). This lab uses `eda.nokia.com/role=…` (same values). ipMTU **1500** (CLAB), not 9000. **No Configlet.**

| | **Option 4** (live) |
|--|---------------------|
| Status | Fabric `fabric-option4-bl-wan` Up. **L3** fail matrix passed (2026-08-26). **L2** unicast A/A passed (2026-08-28): T1 yes, local T4 no (eBGP ASBR / ES-import RT). |
| YAML | `clab/fabric-option4-bl-wan.yaml` + `scripts/eda-label-option4-wan.sh` + `scripts/eda-apply-option4.sh` |
| Nodes | D5 `eda.nokia.com/role=leaf`. SR-1 `eda.nokia.com/role=wan` (Fabric `borderLeafs`). `status.spineNodes: []` |
| Links | 24 `wanEdge` + 18 `wanCore` TopoLinks. Interface CRs labeled to match |
| Underlay | eBGP, BFD, unnumbered IPv6. **Unique ASN per SROS** (101/102/105/106/109/110). BL–BL is External eBGP |
| Overlay | eBGP EVPN on group `bgpgroup-ebgp-fabric-option4-bl-wan`. 84/84 Established. No iBGP RR. No Configlet |
| Type-5 next-hop | **D5 VTEP** (leaf-3 `11.0.0.3` for `172.16.12.0/24`; leaf-2 `11.0.0.1` for `172.16.11.0/24`) |
| Dataplane fail matrix | **L3 passed** — same ping outcomes as Option 1/2. See § **Option 4 fail-matrix retest**. Not an L2/ESI MH suite |

**What else changes vs spine (live dump 2026-08-26, spine-1 + leaf-1):** not only ASN.

EDA `DefaultBGPGroup` still has **no** `nextHopSelf` field (same as Option 3). The box is not “NHS off per neighbor.”

| Knob | Option 4 SROS (borderleaf) | SRL D5 (leaf) |
|------|---------------------------|---------------|
| Instance | `/configure router Base bgp` **`inter-as-vpn true`** | `afi-safi evpn { evpn { inter-as-vpn true } }` |
| Group NHS / next-hop-unchanged | **neither** present | group has no `next-hop-self false` |
| Group | `vpn-apply-import` / `vpn-apply-export` **true** (ISL policies apply to EVPN) | import/export ISL policies |
| Family | ipv4 + ipv6 + evpn | same |

That **`inter-as-vpn`** is the SROS equivalent of SRL EVPN `inter-as-vpn`. Nokia: with `enable-inter-as-vpn`, **EVPN-MPLS** gets NHS + label swap (Option B); **EVPN-VXLAN is re-advertised without changing next-hop**. This lab is VXLAN (`VirtualNetwork` type EVPNVXLAN), so the VTEP stays. It is **not** MPLS Option B.

Spine-role EDA template **does** set instance `inter-as-vpn true` on eBGP overlay (2026-08-26 dump). That is **not** enough: Type-5 NH is still the spine. Extra Configlets (`rr-vpn-forwarding`, `def-recv-evpn-encap vxlan`, group `next-hop-unchanged evpn`) also do not keep VTEP. Borderleaf-role + **unique ASN** (Option 4) is the working eBGP overlay — every SROS–SROS hop is External ASBR.

### Option 1 — which RR is used for insertion? (agree, with a dataplane caveat)

**Agree:** a site-1 leaf is **not** guaranteed to prefer its local RRs. EDA’s one Fabric CR peers `rrClientNodeSelectors` to **every** `rrNodeSelectors` match. Live leaf-1 has iBGP to `11.0.0.1`–`.6`. There is no “local RR only” knob.

**What that does *not* mean:** EVPN **next-hop** is still the originating **D5 VTEP**, not the RR. We already saw that (eBGP overlay rewrote NH to a spine; iBGP overlay does not). Dataplane VXLAN does not “go to whichever RR won.”

**What it *does* mean (control-plane):** the leaf receives the **same NLRI several times** (up to six). After equal LP/AS/MED/NH, tie-break is typically **oldest path** or **lowest peer address** — **not** “nearest site.” A remote spine can win. Today `11.0.0.1` is likely a site-1 spine so local may win by accident of system-IP allocation, not policy.

**Why “not inserting from the local RR” is bad (even though NH is still the VTEP):**

The RR is only a **control-plane copier**. Dataplane VXLAN still goes D5→D5. The harm is that the leaf’s **best path** is whichever copy survived BGP tie-break — often a **remote** RR.

1. **Remote-site fate-sharing.** If the winning advertisement came from a site-3 spine, a WAN blip or that SR-1 reload withdraws (or stale-holds) the path **on every leaf in the fabric**, including site-1 leaves that still have two healthy local RRs sitting on the same LAN. Those local RRs already have the route; the leaf just is not using their copy as best. Overlay reconverges on a far-end TCP session you never needed.
2. **Stale / churn.** Oldest-path tie-break prefers a session that has been up longest. A remote RR that came up first keeps winning. When it flaps, every leaf recomputes, re-downloads, and may briefly black-hole even though local RRs never lost the NLRI.
3. **Wrong failure domain.** A DC you do not own can change *when* site-1 learns (or forgets) a prefix. Option 2 removes that: site-1 leaves only speak to site-1 RRs; remotes reach those RRs over RR–RR. Kill a remote spine and local leaves do not even have a session to lose.
4. **Scale / noise.** Six iBGP EVPN sessions per D5 vs two. Same Type-5 six times. More CPU, more show-output, harder to reason about “who told me this.”

So: Option 1 **does** learn from local RRs (the sessions exist). The bug is **best-path may ignore them**. Option 2 makes “learn from local RR” the only choice.

So: you cannot enforce “always insert from local RR” on Option 1. That is the reason for Option 2.

### Option 2 — decisions (do these in order)

**1. Split the Fabric, not the VNET (yet).**  
Three Fabrics so RR selectors can be per-site. Keep this wiring. Add TopoNode labels `eda.nokia.com/site=site-1|site-2|site-3` (role stays `borderleaf` / `spine`). Each Fabric: local spines = RR, local D5s = RR clients, overlay iBGP **65500** (same AS everywhere so later spine–spine EVPN is iBGP, not eBGP with NH rewrite).

**2. Unique cluster ID per site.**  
e.g. site-1 `10.0.0.1`, site-2 `10.0.0.2`, site-3 `10.0.0.3`. Same cluster on two RRs that peer each other → cluster-list loop, remote EVPN dropped. Intra-site both spines **share** that site’s cluster (normal anycast-RR pair).

**3. Intra-site ISLs stay in the site Fabric; WAN ISLs must not.**  
If every Fabric still selects `eda.nokia.com/role=interSwitch`, WAN cables are ambiguous (far-end spine is in another Fabric). Label **intra-site** `c3`/`c4` (and leaf–spine) as site ISLs. Site-to-site TopoLinks, Interface CRs, and standalone WAN ISL CRs carry **`eda.nokia.com/isl=wan-interSwitch`** (12 links / 24 interfaces). Site Fabrics do **not** select that label (far-end spine is in another Fabric). `role=interSwitch` can stay; identification for WAN is the `isl=` label.

**4. WAN underlay before overlay.**  
Spine–spine iBGP EVPN is TCP to **system IPs**. After the split, those /32s are no longer advertised across sites by in-fabric ISL BGP. Pick one:

| WAN underlay | What it is | Fit |
|--------------|------------|-----|
| **A. eBGP on WAN links (live)** | Standalone ISL CRs labeled `isl=wan-interSwitch` + `bgpgroup-ebgp-wan-interswitch`. ISL derives DefaultInterface + eBGP peers. Accept-all `wan-interswitch-export/import` so spine **system /32s** cross sites. Spine ASNs 105 / 101 / 103. | **Live — three Fabrics only** |
| B. Fourth Fabric | A WAN-only Fabric owning the 2×2 mesh | **Do not use** — spines must not sit in two Fabrics |
| C. Static / IGP | Manual | Avoid in this lab |

ISL CRs need **`bgp.bgpGroup`** (otherwise txn fails: `spec.group` null). Do not put EVPN on the WAN ISL group.

**5. Overlay WAN = iBGP EVPN between spines only (your rule).**  
Site-1 D5s must **not** peer site-2/3 RRs. Pattern: local Fabric already built leaf↔local RR. Then **RR–RR**: each site’s two spines iBGP-EVPN to the four remote spines (or at least 2×2 per site pair, matching the cables). Leaves never see those sessions. EDA Fabric will **not** create this — `DefaultBGPPeer` CRs (`wan-rr-rr-ibgp-option2.yaml`). Omit `nextHopSelf` (SROS rejects `false`, BGP #12). 24/24 Established 2026-08-26.

RR–RR is **non-client** iBGP (mesh of RRs). Each RR reflects **its clients’** routes to the other RRs; it does not need the remote spine to be a route-reflector-client.

**6. One EVPN domain — no RIC.**  
**Design choice:** this lab does **not** use DCI / RouterInterconnect. Remotes learn EVPN over spine–spine iBGP; keep one `vnet-1` (one L3 VNI, three BDs). If EDA later objects to a VN spanning three Fabrics, that is a platform constraint to work through in EVPN, not a reason to add RIC.

**7. Measured 2026-08-26:** leaf iBGP neighbor count **2** (not 6); 24 RR–RR Established; F0 c1↔c3 / c1↔c5 / c3↔c5 OK. Fail matrix **retested on Option 2** — same outcomes as Option 1 (F2iso AllActive isolate, F2iso-edge all OK). `vnet-1` **Degraded** is a known EDA issue with **A/S (SingleActive) LAG** (standby member subinterface); dataplane OK. Fix in **EDA 26.8.1**. Remote-RR kill not injected.

**Out of scope for Option 2:** edge-shutdown-on-isolate workflow; SROS WAN `ip link` caveat; changing the cables; **RIC / RT stitch**.

## Previous single-uplink snapshot (not in use)

Do not treat as fixed. This is the **previous** wiring: one leaf–spine cable per local spine, one intra-site `c3`, single-homed clients. Same Fabric object as the live topology. Not a second design option.

**Status (2026-08-26 BFD full retest):** Live Fabric has underlay BFD. Numbers below are this pass only (20s settle, restore between cases). Pre-BFD rows are superseded.

BFD on leaf-1: both ISL sessions **UP**. Clients still single-homed.

**Proof of injection**

- **SRL** (F1, F2, F3, F7): `ip link` **DOWN** on the D5; extra eBGP neighbor gone. These faults are real.
- **SROS** (F4, F5, F6): Linux **DOWN** on the injected SR-1 veth; **peer SROS stayed UP** (e.g. F5 spine-3 `c5` still UP). srsim/DPDK may not take the port down. Treat F4–F6 OK as **client pings OK under that injection**, not as proof the WAN/c3 NOS link died.

| ID | Faults | Injection verified? | c1 GW | c1→c2 | c1→12.254 | c1→c3 | c1→13.254 | c1→c5 | c3→c1 | c3→11.254 | c5→c1 | Status |
|----|--------|---------------------|-------|-------|-----------|-------|-----------|-------|-------|-----------|-------|--------|
| F0 | none | n/a | OK | OK | OK | OK | OK | OK | OK | OK | OK | **OK** |
| F1 | leaf-1 `e1-1` | yes (DOWN; 1 eBGP left; VTEP 11.0.0.7 ping OK) | OK | OK | OK | OK | OK | OK | OK | OK | OK | **OK** |
| F2 | leaf-1 `e1-1`+`e1-2` | yes (both DOWN) | OK | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | **OK** | FAIL | **Expected isolate** |
| F3 | leaf-1 `e1-1` + leaf-3 `e1-1` | yes (both DOWN) | OK | OK | OK | OK | OK | OK | OK | OK | OK | **OK** |
| F4 | site-1 `c3` both Linux ends | Linux DOWN; SROS peer effect unknown | OK | OK | OK | OK | OK | OK | OK | OK | OK | **OK** (see SROS caveat) |
| F5 | spine-1 `c3` + `c5` | Linux DOWN on spine-1; **spine-3 `c5` still UP**; VTEP .8/.9/.10 ping OK | OK | OK | OK | OK | OK | OK | OK | OK | OK | **OK pings; WAN fault unverified in NOS** |
| F6 | spine-1 `c5` + spine-3 `c7` | Linux DOWN; **peers `c5`/`c7` still UP** | OK | OK | OK | OK | OK | OK | OK | OK | OK | **OK pings; WAN fault unverified in NOS** |
| F7 | leaf-1+leaf-2 `e1-1` (lose spine-1 locally) | yes (both DOWN). RR `11.0.0.1` **still pingable** via spine-2 | OK | OK | OK | OK | OK | OK | OK | OK | OK | **OK**; not a dead RR |
| F8 | restore | n/a | OK | OK | OK | OK | OK | OK | OK | OK | OK | **OK** |

**F2 with BFD (measured):** isolating leaf-1 no longer black-holes **11.254** for remotes (`c3→11.254 OK`). `c5→c1` / `c3→c1` FAIL because **11.1** only exists on leaf-1. That is correct MH anycast. Pre-BFD F2 had `c3→11.254 FAIL` — stale Type-5 NH.

**F5/F6:** host `/32` vs `/24` fail from the pre-BFD run **did not reproduce**. Either BFD fixed it, or SROS never saw the WAN pull (peer still UP). Need SROS `shutdown` or `docker stop` to fault WAN for certain.

**F7:** taking both site-1 D5 uplinks to spine-1 does **not** kill RR `11.0.0.1` (still one hop via remaining spine). Full RR down still needs SROS port shutdown or stop the SR-1.

**Still open (certain):** F2 host **11.1** when that D5 is isolated — dual-home c1 (AllActive) should be retested. F4–F6 WAN/c3 **unverified** on SROS. Hard RR/spine death **not tested**.

**When tested:** 2026-08-25, live `clab-3-site-bl-spine`, one Fabric **eBGP UL + iBGP OL**, `vnet-1`. Clients single-homed on D5 `e1-5`. Each D5 had **one** link to each local spine (`e1-1`, `e1-2`). Intra-site spines: one `c3` ISL. WAN: 2×2 between every site pair.

**How:** `ip link set <veth> down` inside the node (cable pull). Max **two** concurrent downs. Restore before the next case. Ping 3×2s from c1 / c3 / c5.

**Clients:** c1=`172.16.11.1` (leaf-1), c2=`172.16.11.2` (leaf-2), c3=`172.16.12.1` (leaf-3), c5=`172.16.13.1` (leaf-5). Anycast GWs `.254` per site.

**Settle:** first pass 12s (F3 invalid — BGP not back from F2). Canonical rows are **25s settle** except F4 and F6 (12s; F4 already all-OK, F6 matched F5).

| ID | Failures (≤2) | c1 GW | c1→c2 | c1→12.254 | c1→c3 | c1→13.254 | c1→c5 | c3→c1 | c3→11.254 | c5→c1 |
|----|---------------|-------|-------|-----------|-------|-----------|-------|-------|-----------|-------|
| F0 | none | OK | OK | OK | OK | OK | OK | OK | OK | OK |
| F1 | leaf-1 `e1-1` (to spine-1) | OK | FAIL (no BFD) / **OK with BFD** | OK | OK | OK | OK | OK | OK | OK |
| F2 | leaf-1 `e1-1`+`e1-2` (isolate D5) | OK | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | **FAIL** | FAIL |
| F3 | leaf-1 `e1-1` + leaf-3 `e1-1` | OK | **FAIL** | OK | OK | OK | OK | OK | OK | OK |
| F4 | site-1 spine pair `c3` | OK | OK | OK | OK | OK | OK | OK | OK | OK |
| F5 | site-1 `c3` + WAN spine-1 `c5` (to site-2) | OK | OK | OK | **FAIL** | OK | OK | **FAIL** | OK | OK |
| F6 | WAN s1–s2 (`c5`) + WAN s2–s3 (spine-3 `c7`) | OK | OK | OK | **FAIL** | OK | OK | **FAIL** | OK | OK |
| F7 | iBGP `reset-peer` to RR `11.0.0.1` | OK | OK | OK | OK | OK | OK | OK | OK | OK |
| F8 | all restored | OK | OK | OK | OK | OK | OK | OK | OK | OK |

---

### F0 — baseline

**Injection:** none.

**Result:** all nine checks OK (local GW, same-site host, both remote GWs, both remote hosts, and reverse c3/c5 → site-1).

**Issue:** none. Service and local connectivity healthy before faults.

---

### F1 — one leaf–spine uplink (leaf-1 → spine-1)

**Injection:** `leaf-1-site-1` `e1-1` down. **One** failure. Remaining: leaf-1 `e1-2` → spine-2.

**Topology impact:** leaf-1 loses **all** adjacency to spine-1 (there is only one cable to that spine). eBGP to spine-1 gone; eBGP to spine-2 stayed Established. All six iBGP RR sessions (AS 65500) stayed up (recursive via the remaining uplink).

**Result (25s):** routed / Type-5 OK (c1 → site-2/3 GWs and hosts; c3/c5 → 11.1 and 11.254). **c1 → c2 FAIL.** Local c1 → 11.254 OK.

**Expected:** same-subnet c1→c2 should also survive on the remaining uplink (BD/Type-2 via leaf-2 VTEP, same underlay that still carried Type-5).

**Issue (2026-08-25, no BFD):** **same-site L2/EVPN Type-2 to the pair D5 failed** with one spine cut off, even though L3 VNI to other sites worked.

**Retest 2026-08-26 with BFD:** Fabric `underlayProtocol.bfd.enabled: true` (1000 ms × 3). Leaf-1 BFD **up** on `ethernet-1/1.0` and `ethernet-1/2.0` (IPv6 LL). eBGP peers flag **`DB`**.

| Check | F0 (both uplinks) | F1 (`e1-1` down) |
|-------|-------------------|------------------|
| `11.0.0.7/32` (leaf-2 VTEP) | active BGP, ping 0% loss, ttl 63 | still **active**, ping **0% loss**, ttl 62; NHG modified at link-down |
| VXLAN to `11.0.0.7` | ECMP `e1-1` and `e1-2` | **only** `ethernet-1/2.0` |
| eBGP AS 101 | two peers | one peer (spine-2) |
| c1→c2 | OK | **OK** at 28s (underlay already good at 8s) |
| c1→12.1 | OK | OK |

The pair-leaf `/32` was **never missing** via spine-2. The earlier c1→c2 FAIL was **stale VXLAN ECMP** to the down `e1-1` next-hop (hash blackhole), not unreachable leaf-2 and not proxy-ARP by design. BFD on ISL eBGP is the knob that strips that NH immediately. F1 with BFD is **not** a remaining overlay bug.

---

### F2 — both leaf–spine uplinks (isolate leaf-1)

**Injection:** leaf-1 `e1-1` **and** `e1-2` down. **Two** failures on the same D5.

**Topology impact:** leaf-1 has no fabric underlay. Client-1 still on-link to local IRB.

**Result (25s):** c1 → 11.254 **OK** (local IRB). All other checks **FAIL**, including **c3 → 11.254** and **c5 → 11.1**.

**Expected:** lose c1 and 11.1 (host lives only on leaf-1). **Keep** remote reachability to **11.254** via leaf-2 (same anycast GW). Keep c3/c5 ↔ leaf-2 / site-2 / site-3.

**Issue:** **anycast GW does not fail over.** Remotes still appear to use isolated leaf-1 as Type-5 next-hop for `172.16.11.0/24` (or a more-specific) instead of leaf-2, for at least 25s after both uplinks down. Isolating one MH leaf black-holes the **site** prefix, not only that leaf’s hosts. Local service on leaf-1 (GW) remains.

---

### F3 — one uplink down on two sites

**Injection:** leaf-1 `e1-1` **and** leaf-3 `e1-1` down. **Two** failures, different sites. Each leaf still has `e1-2`.

**Result (25s):** same pattern as F1 — only **c1 → c2 FAIL**; all Type-5 / GW / c3→c1 / c5→c1 OK. (12s pass after F2 was almost all FAIL — **ignore**; BGP had not reconverged.)

**Expected:** all OK, including c1→c2, if F1 Type-2 were healthy.

**Issue:** **same as F1** (site-1 pair BD path). Dual single-uplink did **not** take down cross-site IP. c3’s remaining uplink was enough for Type-5. No extra issue from combining two sites.

---

### F4 — intra-site spine ISL (site-1 `c3`)

**Injection:** `spine-1-site-1` `e1-1-c3-1` down. **One** failure. WAN 2×2 still connects spine-1 and spine-2 via other sites / remaining mesh.

**Result (12s):** all nine checks OK.

**Expected:** all OK.

**Issue:** none. One spine-pair ISL is not required for IP while leaf–spine and WAN 2×2 remain.

---

### F5 and F6 — why GWs work but c1↔c3 hosts fail

These two are **the same overlay symptom**. They are **not** “site-2 is partitioned.” They were run **before BFD** (2026-08-25). F1 later showed that class of fail can be a **stale ECMP next-hop**; F5/F6 have **not** been retested with BFD.

**Who lives where**

- C1 `172.16.11.1` only on **leaf-1**. C3 `172.16.12.1` only on **leaf-3**.
- `172.16.11.254` / `172.16.12.254` are **anycast** on **both** D5s at that site (leaf-1+2, leaf-3+4).

**How the pings are routed (VRF `router-1`)**

| Ping | Lookup | Next-hop |
|------|--------|----------|
| c1 → **12.254** | Type-5 **`172.16.12.0/24`** | **either** leaf-3 or leaf-4 VTEP (ECMP / anycast) |
| c1 → **12.1** | Type-5 **`172.16.12.1/32`** (from `hostRoutePopulate.dynamic`) | **only leaf-3** VTEP |
| c3 → **11.254** | Type-5 **`172.16.11.0/24`** | **either** leaf-1 or leaf-2 |
| c3 → **11.1** | Type-5 **`172.16.11.1/32`** | **only leaf-1** VTEP |

So the GW can succeed by landing on the **pair** leaf even if the leaf that owns the client is a bad underlay next-hop. The host ping **must** hit that one VTEP.

**F5 injection** (two links on **spine-1**):

1. Site-1 pair ISL `c3` (spine-1–spine-2) — F4 already proved this **alone** does nothing.
2. WAN **spine-1 `c5` ↔ spine-3** — one of four s1–s2 cables. That cable is the **direct** path leaf-1 → spine-1 → spine-3 → leaf-3.

Still up: spine-1↔spine-4, spine-2↔spine-3, spine-2↔spine-4, plus all s1–s3 / s2–s3.

**F6 injection:** same WAN **spine-1 `c5`** plus one **s2–s3** WAN (spine-3 `c7`). No `c3`. Site-3 host pings still OK, so the s2–s3 pull did not matter. The repeated fail is **s1–s2 host `/32`**, and F5/`c3` is a red herring.

**Observed:** `.254` GWs and site-3 OK; **c1→12.1 and c3→11.1 FAIL.** Local c1→c2 OK.

**What it is not:** a dead site-2 (otherwise 12.254 would fail too).

**What it likely is:** more-specific `/32` to **one** VTEP still using (or hashing to) the pulled WAN hop, while the `/24` can use the other site D5. Same family as old F1, on a WAN ISL instead of a leaf–spine ISL. Confirm by retesting F5 with BFD and pinging leaf-1 → leaf-3 **system `/32`** during the fault.

---

### F7 — taking out one RR vs taking out a spine

All six spines are EVPN RRs (`11.0.0.1`–`.6`). Each D5 iBGP-peers **every** RR. Losing **one** RR should be fine if the other five stay up **and** underlay to the VTEPs still works.

**Isolating a spine is not an overlay-only test.** That node is both RR and underlay. You also lose both local D5s’ link to that spine (F1 on two leaves), that spine’s WAN ports (two of four ISLs to each remote site), and `c3` if it sits there. Overlay should still work (five RRs) if BFD clears dead next-hops. A fail is then underlay, not “clients need all six RRs.”

**Reset-peer + iptables (2026-08-25):** session came back in ~10s. Not a downed RR.

**Linux veth down on all spine-1 fabric ports (2026-08-26):** **did not isolate the RR.** iBGP to `11.0.0.1` stayed Established; ping `11.0.0.1` 0% loss, ttl 63 (still one hop). srsim/DPDK ignores container `ip link`. Client pings all OK — invalid RR-down. A real test is SROS port `shutdown` or `docker stop` of the SR-1 (then recover).

---

### F8 — post-test baseline

**Injection:** all links restored.

**Result:** all nine checks OK.

**Issue:** none. Lab left healthy.

---

### Issues after BFD full retest

| ID | Status | What remains |
|----|--------|----------------|
| F1 / F3 | **OK** | — |
| F2 | **OK for anycast GW**; host 11.1 dies | Dual-home: shut **edge** on the isolated D5 until it rejoins (live F2iso-edge) |
| F4–F6 | Pings OK; **WAN/c3 not proven down on SROS** | Retest with SROS `shutdown` / stop if you need WAN certainty |
| F7 | Local spine-1 loss **OK**; RR still up | Hard RR down = stop SR-1 |
| Clients | Dual-home live (c1/c5 AA LACP, c3 SA static) | Retested on the live topology (2026-08-26). |

---

## Lab topology — extra uplinks + ESI LAG

**This is the lab wiring.** Overlay options reuse these cables. Overlay is still iBGP AS **65500**, cluster **10.0.0.1**, all six spines as RR (Option 1 snapshot). VNET is still one `vnet-1`. What changed from the archived single-uplink snapshot is cables and how hosts attach.

| Item | Previous snapshot (catalog above) | Lab topology (this section; **live**) |
|------|----------------------------|-------------------------------------|
| Fabric CR | `3-site-bl-spine` eBGP UL + iBGP OL + BFD | **same object** |
| D5 uplinks | 2 per D5 (`e1-1` spine-1, `e1-2` spine-2) | **4 per D5** (`e1-1`+`e1-3` spine-1, `e1-2`+`e1-4` spine-2) |
| Intra-site spine ISL | `c3` | `c3` + `c4` |
| WAN | 2×2 per site pair | unchanged |
| c1 `172.16.11.1` | single-home leaf-1 `e1-5` | AllActive LACP `lag-client-1-site-1` (leaf-1 `e1-5` + leaf-2 `e1-6`) |
| c3 `172.16.12.1` | single-home leaf-3 `e1-5` | SingleActive static LAG + host active-backup (`lag-client-3-site-2`) |
| c5 `172.16.13.1` | single-home leaf-5 `e1-5` | AllActive LACP `lag-client-5-site-3` |
| c2 / c4 / c6 | single-home even-leaf `e1-5` | unchanged |

**When tested:** 2026-08-26, 20s settle, restore between cases, ping 3×2s. Same nine-check matrix as the previous snapshot. Leaf-1 had **four** ISL eBGP (BFD UP on `ethernet-1/1`…`1/4`). Injection still `ip link set <veth> down` inside the node.

**Proof of injection (this pass)**

- **SRL** (F1, F2, F2iso, F3, F7, F9): `ip link` **DOWN** on the D5. F1 dropped 4→3 eBGP; F2 dropped to 2 eBGP (`e1-3`/`e1-4` still Established); F2iso left **no** underlay eBGP on leaf-1.
- **SROS** (F4, F5, F6): Linux **DOWN** on the injected SR-1 veth; **peer SROS stayed UP** (F5/F6 `spine-3 c5` / `spine-5 c7` still UP). Same srsim caveat as the previous snapshot.
- **F9 / F2iso-edge:** leaf-1 `e1-5` DOWN; c1 bond eth1 **down**, eth2 **up**.
- **F10:** client-3 eth1 DOWN; Active Slave **eth2**.
- **F2iso-edge follow-up (2026-08-26):** isolate with edge still UP = host ECMP FAIL. Shut `e1-5` until fabric rejoins = all nine OK. Restore uplinks first, then edge.

### Lab topology result table

| ID | Faults | c1 GW | c1→c2 | c1→12.254 | c1→c3 | c1→13.254 | c1→c5 | c3→c1 | c3→11.254 | c5→c1 | Status |
|----|--------|-------|-------|-----------|-------|-----------|-------|-------|-----------|-------|--------|
| F0 | none | OK | OK | OK | OK | OK | OK | OK | OK | OK | **OK** |
| F1 | leaf-1 `e1-1` (1 of 4) | OK | OK | OK | OK | OK | OK | OK | OK | OK | **OK** |
| F2 | leaf-1 `e1-1`+`e1-2` (2 of 4) | OK | OK | OK | OK | OK | OK | OK | OK | OK | **OK** (not isolate) |
| F2iso | leaf-1 `e1-1`…`e1-4` (true isolate, **edge still UP**) | OK | FAIL | FAIL | FAIL | FAIL | FAIL | FAIL | **OK** | FAIL | **ECMP to isolated leaf** |
| F2iso-edge | same isolate **+ shut leaf-1 `e1-5`** | OK | OK | OK | OK | OK | OK | OK | OK | OK | **OK** (edge down until rejoin) |
| F3 | leaf-1 `e1-1` + leaf-3 `e1-1` | OK | OK | OK | OK | OK | OK | OK | OK | OK | **OK** |
| F4 | site-1 `c3` both Linux ends | OK | OK | OK | OK | OK | OK | OK | OK | OK | **OK** (`c4` still UP; SROS caveat) |
| F5 | spine-1 `c3` + `c5` | OK | OK | OK | OK | OK | OK | OK | OK | OK | **OK pings; WAN fault unverified in NOS** |
| F6 | spine-1 `c5` + spine-3 `c7` | OK | OK | OK | OK | OK | OK | OK | OK | OK | **OK pings; WAN fault unverified in NOS** |
| F7 | leaf-1+leaf-2 `e1-1` | OK | OK | OK | OK | OK | OK | OK | OK | OK | **OK** |
| F8 | restore | OK | OK | OK | OK | OK | OK | OK | OK | OK | **OK** |
| F9 | leaf-1 `e1-5` (c1 LAG member) | OK | OK | OK | OK | OK | OK | OK | OK | OK | **OK** |
| F10 | client-3 eth1 (SA primary) | OK | OK | OK | OK | OK | OK | OK | OK | OK | **OK** (slave → eth2) |
| F11 | final restore | OK | OK | OK | OK | OK | OK | OK | OK | OK | **OK** |

### Comparison with previous single-uplink snapshot (final BFD results)

Previous column is the 2026-08-26 BFD retest on **single-uplink / single-home** (table in the archived snapshot). New column is this pass. Same check set; F2iso / F2iso-edge / F9 / F10 exist only on the live topology.

| ID | What was pulled | Previous snapshot (BFD, single-uplink) | Lab topology (extra uplinks + ESI LAG) |
|----|-----------------|---------------------------------|--------------------------------------|
| F0 | none | all nine **OK** | all nine **OK** |
| F1 | leaf-1 `e1-1` | all nine **OK** (BFD stripped stale NH) | all nine **OK** (3 of 4 uplinks left, including a second cable to the same spine) |
| F2 | leaf-1 `e1-1`+`e1-2` | **isolate:** c1 GW OK; c1→c2 / cross-site / c3→c1 / c5→c1 **FAIL**; c3→11.254 **OK** | **all nine OK** — same two cables no longer isolate the D5 (`e1-3` to spine-1 and `e1-4` to spine-2 stayed up) |
| F2iso | all four leaf-1 fabric ports, **edge still UP** | *(this was F2 on A)* | Host still **ECMP/LACP onto isolated leaf-1**. Same FAIL pattern as A F2. Anycast `11.254` via leaf-2 OK |
| F2iso-edge | isolate **+ shut edge `e1-5` until leaf rejoins** | n/a | **all nine OK** — LACP drops eth1; c1 uses leaf-2. Restore fabric first, then the member |
| F3 | one uplink on two sites | all nine **OK** | all nine **OK** |
| F4 | site-1 `c3` | all nine **OK** (SROS NOS effect unknown) | all nine **OK**; extra `c4` still UP (SROS caveat unchanged) |
| F5 | `c3` + WAN spine-1 `c5` | all nine **OK**; peer SROS still UP | all nine **OK**; peer `spine-3 c5` still **UP** |
| F6 | WAN `c5` + `c7` | all nine **OK**; peer SROS still UP | all nine **OK**; peer `c5`/`c7` still **UP** |
| F7 | both site-1 D5s `e1-1` | all nine **OK**; RR `11.0.0.1` still reachable | all nine **OK**; each D5 still has `e1-3` to spine-1 |
| F8 | restore | all nine **OK** | all nine **OK** |
| F9 | c1 LAG member (leaf-1 `e1-5`) | n/a (single-home) | all nine **OK** — LACP dropped eth1; traffic on eth2/leaf-2 |
| F10 | c3 primary slave (eth1) | n/a (single-home) | all nine **OK** — active-backup moved to eth2/leaf-4 |

**What extra links changed:** F2 (two fabric pulls on one D5) is no longer a D5 isolate. That is the only F0–F8 same-injection result that moved from “isolate / FAIL” to **OK**. F1/F3/F4–F8 were already OK on A with BFD.

**What dual-home changed:** pulling the **access** member (F9) or the **SA primary** (F10) is fine. Isolating the D5 **underlay** while the LAG member stays up (F2iso) is expected AllActive: c1 still ECMP onto isolated leaf-1. **Required action:** shut the edge (`leaf-1 e1-5`) until the leaf rejoins, then restore the member (F2iso-edge). This lab does not auto-isolate the edge on uplink loss.

**Still open (certain):** F4–F6 WAN/c3 unverified on SROS (`shutdown` / `docker stop`). Hard RR death not tested. Edge shutdown on isolate is **manual** until a workflow automates it (do not treat as a remaining overlay bug).

### F2 vs F2iso vs F9 (lab topology)

| Case | Fabric on leaf-1 | c1 LAG members | c1 sourced pings | Remote → 11.1 | Remote → 11.254 |
|------|------------------|----------------|------------------|---------------|-----------------|
| F2 (2 of 4 uplinks) | still up (`e1-3`,`e1-4`) | both UP | OK | OK | OK |
| F2iso (0 of 4, edge UP) | none | both UP (LACP still happy) | FAIL | FAIL | OK |
| F2iso-edge (0 of 4 + `e1-5` down) | none | eth1 down, eth2 up | OK | OK | OK |
| F2iso-rejoin (fabric up, edge still down) | all four up | eth1 down, eth2 up | OK | OK | OK |
| F9 (`e1-5` down, fabric up) | all four up | eth1 down, eth2 up | OK | OK | OK |

**Isolate procedure:** AllActive c1 **will** keep hashing to leaf-1 while `e1-5` is up. Shut that edge until the D5 has fabric again, then bring the member back. Verified 2026-08-26: F2iso FAIL → F2iso-edge all OK → rejoin with edge down all OK → edge restore all OK. **Automation:** a later workflow will shut/restore the edge on isolate/rejoin; until then this is a **manual** step.

**Upstream vs remote during F2iso (edge still UP, captured 2026-08-26):** Remotes do **not** overlay-ECMP to isolated leaf-1 (VTEP has no underlay). `c3→11.254` OK via leaf-2. `c3→c1` is **not** a dead-VTEP hash: leaf-2 ARPs for `11.1` on eth2, c1’s ARP **reply goes out eth1** (isolated leaf), leaf-2 never learns `11.1` (ARP table had c2 only), then `11.254` returns Destination Host Unreachable. No ICMP echo reached c1 on either slave. Shutting the edge forces ARP/LACP onto leaf-2 and both directions recover. Lab left healthy.

## Option 2 fail-matrix retest (three Fabrics) — 2026-08-26

Same cables, same ESI LAG, **same injections** as the Option 1 lab-topology table above. Overlay is now three site Fabrics + WAN `isl=wan-interSwitch` eBGP + 24 RR–RR iBGP EVPN. Leaf iBGP stayed **2** (local spines) through the run. `vnet-1` Degraded = known A/S LAG issue (EDA 26.8.1).

**When tested:** 2026-08-26 13:49–14:04 local, 20s settle, `scripts/eda-fail-matrix-extra.sh` then F2iso-edge follow-up. Lab restored (F0 OK, leaf-1 `e1-1`/`e1-5` UP).

| ID | Option 1 (B, earlier) | Option 2 (this pass) |
|----|----------------------|----------------------|
| F0 | all nine OK | all nine **OK** (4 eBGP + BFD UP, c1 LACP both up, c3 active eth1) |
| F1 | OK (4→3 eBGP) | **OK** (3 eBGP left) |
| F2 | OK (not isolate; 2 eBGP left) | **OK** |
| F2iso | c1 GW OK; overlay FAIL; `c3→11.254` OK | **Same pattern** on retest. First script pass had `c1→11.254` FAIL (timing); immediate retest **c1 GW OK** + same overlay FAIL |
| F2iso-edge | all nine OK | all nine **OK** |
| F2iso-rejoin | all nine OK | all nine **OK** |
| F3–F8 | all OK (F4–F6 SROS `ip link` caveat) | **OK** (same caveat: peer SROS veth stayed UP on F5/F6) |
| F9 | OK (c1 eth1 down, eth2 up) | **OK** |
| F10 | OK (c3 active → eth2) | **OK** |
| F11 | OK | **OK** |

**Verdict:** Option 2 is **not different** from Option 1 on this dataplane matrix. Isolate/AllActive behaviour is the host LAG, not which RR the leaf peers. Overlay control-plane (local RR only) does not change F0–F11 ping outcomes. Remote-RR kill (Option 2-specific) still not injected.

## Option 3 fail-matrix retest (one Fabric eBGP UL+OL + Configlet) — 2026-08-26

**Live again 2026-08-26 evening** (restored from Option 4) with a second Configlet trial — see § **Option 3 Configlet trial**. First pass used only `sros-evpn-nh-unchanged`. Confirmed before that first run: Fabric `3-site-bl-spine` OL=EBGP UL=EBGP **Up**; Configlet `sros-evpn-nh-unchanged` endpoints = all six spines; group `bgpgroup-ebgp-3-site-bl-spine` Up; leaf-1 **4** eBGP Established + BFD UP on `ethernet-1/1`…`1/4`; c1 LACP both slaves up; c3 active-backup eth1.

**When tested:** 2026-08-26 15:13–15:31 local, 20s settle, `scripts/eda-fail-matrix-extra.sh` then F2iso-edge follow-up. Lab restored to the same F0 (local OK, cross-site FAIL). Fabric still Up; Configlet still present.

**F0 (full baseline, not just the nine-check row):** all local GW and same-site client pings **OK**. **Every cross-site ping FAIL** (`c1→12.254` / `13.254` / c3 / c5, `c3→c1` / `11.254`, `c5→c1` / c3, `c2→c3`, `c4→c6`). Remote anycast GW (`c3→11.254`) also FAIL — Type-5 NH is a spine, so remotes cannot use leaf-2’s anycast either.

| ID | Option 1/2 (B) | Option 3 (this pass) |
|----|----------------|----------------------|
| F0 | all nine OK | **local OK** (c1 GW, c1→c2); **all seven cross-site FAIL** |
| F1 | OK (4→3 eBGP) | same as F0 (3 eBGP left) |
| F2 | OK (not isolate; 2 eBGP left) | same as F0 |
| F2iso | c1 GW OK; overlay FAIL; `c3→11.254` **OK** | c1 GW **OK**; c1→c2 **FAIL** (AllActive ECMP onto isolated leaf); **all remotes FAIL** including `c3→11.254` |
| F2iso-edge | all nine OK | **local OK** (c1 GW, c1→c2; eth1 down / eth2 up); cross-site still FAIL. Follow-up first isolate had c1 GW FAIL (20s timing; same glitch as Option 2 first pass) |
| F2iso-rejoin | all nine OK | local OK; cross FAIL |
| F3–F8 | all OK (F4–F6 SROS `ip link` caveat) | same as F0. F5/F6: peer SROS veth stayed **UP** (same caveat) |
| F9 | OK (c1 eth1 down, eth2 up) | **local LAG failover OK**; cross FAIL |
| F10 | OK (c3 active → eth2) | **local SA failover OK** (active → eth2); cross FAIL |
| F11 | OK | same as F0 |

**Verdict:** Option 3 **did not pass**. The suite is dominated by the F0 overlay bug (SROS EVPN NH = spine). Same-site dataplane and access LAG failover still work. F2iso still shows AllActive hashing onto an isolated D5; shutting `e1-5` recovers **local** c1→c2, not cross-site. Configlet + spine-role eBGP overlay is **not** equivalent to Option 1/2. **Option 4** (SROS as borderleaf, unique ASN) is the working eBGP UL/OL design.

## Option 4 fail-matrix retest (leaf + SROS borderleaf, eBGP UL+OL) — 2026-08-26

**Live (2026-08-26 17:08 re-apply after Option 3 Configlet trial).** Fabric `fabric-option4-bl-wan` OL=EBGP UL=EBGP **Up**. No Configlet. D5s `role=leaf`, SR-1s `role=wan` / Fabric borderleafs. 24 wanEdge + 18 wanCore. Group `bgpgroup-ebgp-fabric-option4-bl-wan` Up. Unique SROS ASNs (101/102/105/106/109/110). Type-5 NH = D5 VTEP (`11.0.0.3` for `172.16.12.0/24`). `vnet-1` **Up**. F0 all OK. Fail matrix 17:11–17:25 **passed** (F2iso-edge all OK; F11 two c1↔c3 FAIL then final F0 all OK — same settle as first Option 4 pass).

**When tested:** 2026-08-26 15:48–16:03 local, 20s settle, `scripts/eda-fail-matrix-extra.sh` then F2iso-edge follow-up. Lab restored: full F0 **all OK**, Fabric Up.

| ID | Option 1/2 (B) | Option 4 (this pass) |
|----|----------------|----------------------|
| F0 | all nine OK | all nine **OK** (4 eBGP to ASN 101+102, BFD UP, c1 LACP both up, c3 active eth1) |
| F1 | OK (4→3 eBGP) | **OK** |
| F2 | OK (not isolate; 2 eBGP left) | **OK** |
| F2iso | c1 GW OK; overlay FAIL; `c3→11.254` OK | **Same isolate pattern.** Script pass: c1 GW FAIL (20s timing); `c3→11.254` **OK**; overlay FAIL |
| F2iso-edge | all nine OK | all nine **OK** |
| F2iso-rejoin | all nine OK | all nine **OK** |
| F3–F8 | all OK (F4–F6 SROS `ip link` caveat) | **OK** (same caveat: F5/F6 peer SROS veth stayed UP) |
| F9 | OK | **OK** |
| F10 | OK | **OK** (c3 active → eth2) |
| F11 | OK | two c1↔c3 FAIL (settle after F10 restore); **final F0 all OK** |

**Verdict:** Option 4 **passed as L3** (2026-08-26). Same IRB unicast dataplane as Option 1/2. Borderleaf role + unique ASN keeps Type-5 NH on the D5 VTEP under eBGP overlay. **L2 unicast AllActive also works** (2026-08-28): Type-1 aliasing, stretched BD ping 0% loss. **Local Type-4 DF does not:** eBGP ASBR does not re-advertise ES-import RT (same boxes reflected T4 as Option 2 iBGP RRs). Isolate/AllActive F2iso-edge is still the host LAG. Complete MH CP: Option 1 or 2.