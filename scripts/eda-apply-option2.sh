#!/bin/bash
# Option 2 from a fresh integrate: Clos labels, three site Fabrics, WAN eBGP,
# RR-RR iBGP EVPN (peer IPs from live system /32s), ESI LAGs, stretched L2 VNET.
# Run on k0r4. YAML expected in /tmp (copy from Documents/eda-3-site-bl-spine/clab/).
# WAN ISL ASNs are NEVER taken from the YAML as-is: eda-sync-wan-isl-asns.py
# reads Fabric.status.spineNodes.underlayAutonomousSystem (asn-pool reallocates
# every rebuild). SKIP_FABRIC=1 skips steps 1-3 when fabrics already exist.
set -euo pipefail
NS=clab-3-site-bl-spine
SKIP_FABRIC=${SKIP_FABRIC:-0}
SKIP_WAN=${SKIP_WAN:-0}
TB=$(kubectl -n eda-system get pods -l eda.nokia.com/app=eda-toolbox -o jsonpath='{.items[0].metadata.name}')

if [ "$SKIP_FABRIC" != 1 ]; then
  echo '=== 1. Clos roles (D5=borderleaf, SR-1=spine) ==='
  sed -i 's/\r$//' /tmp/eda-label-option3-spine.sh /tmp/eda-label-wan-interswitch.sh /tmp/eda-apply-option2-fabrics.sh
  bash /tmp/eda-label-option3-spine.sh

  echo '=== 2. WAN TopoLink ID labels ==='
  bash /tmp/eda-label-wan-interswitch.sh || true

  echo '=== 3. Site labels + three Fabrics ==='
  bash /tmp/eda-apply-option2-fabrics.sh
else
  echo '=== skip 1-3 (fabrics already applied) ==='
fi

if [ "$SKIP_WAN" != 1 ]; then
echo '=== 4. WAN eBGP policies + group + ISLs (ASNs from live Fabric status) ==='
sed -i 's/\r$//' /tmp/eda-sync-wan-isl-asns.py
kubectl apply -f /tmp/wan-bgp-policies-option2.yaml
kubectl apply -f /tmp/wan-bgp-group-option2.yaml
echo '--- wait until fabric-site-* have spine underlayAutonomousSystem ---'
ready=0
for i in $(seq 1 48); do
  if python3 /tmp/eda-sync-wan-isl-asns.py; then
    ready=1
    break
  fi
  echo "  waiting for fabric spineNodes ASNs ($i)"
  sleep 5
done
[ "$ready" = 1 ] || { echo 'ERROR: fabric spine ASNs never appeared'; exit 1; }
python3 /tmp/eda-sync-wan-isl-asns.py --rewrite /tmp/wan-isls-option2.yaml
kubectl apply -f /tmp/wan-isls-option2.yaml
python3 /tmp/eda-sync-wan-isl-asns.py --verify
echo 'waiting for WAN ISLs...'
for i in $(seq 1 36); do
  kubectl -n "$NS" get isl -l eda.nokia.com/isl=wan-interSwitch \
    -o custom-columns='NAME:.metadata.name,OPER:.status.operationalState' --no-headers 2>/dev/null || true
  n=$(kubectl -n "$NS" get isl -l eda.nokia.com/isl=wan-interSwitch \
    -o jsonpath='{range .items[*]}{.status.operationalState}{"\n"}{end}' 2>/dev/null | grep -c '^Up$' || true)
  echo "  wan-isl Up=$n / 12 ($i)"
  [ "$n" = 12 ] && break
  sleep 10
done
else
  echo '=== skip 4 (WAN ISLs already Up) ==='
fi

sysip() {
  local node=$1 ip
  # DefaultRouter is EDA-native. edactl jsonpath is empty for this CR; parse YAML.
  ip=$(kubectl -n eda-system exec "$TB" -- \
    edactl get defaultrouter "router-${node}" -n "$NS" -o yaml 2>/dev/null \
    | awk '/^[[:space:]]*routerID:/{print $2; exit}')
  ip=${ip//$'\r'/}
  printf '%s' "$ip"
}

echo '=== 5. Generate RR-RR peers from live system IPs ==='
declare -A SIP
for n in spine-1-site-1 spine-2-site-1 spine-3-site-2 spine-4-site-2 spine-5-site-3 spine-6-site-3; do
  SIP[$n]=$(sysip "$n")
  echo "  $n ${SIP[$n]}"
  [ -n "${SIP[$n]}" ] || { echo "ERROR: no system IP for $n"; exit 1; }
done

python3 - <<PY
from pathlib import Path
sip = {
    "spine-1-site-1": "${SIP[spine-1-site-1]}",
    "spine-2-site-1": "${SIP[spine-2-site-1]}",
    "spine-3-site-2": "${SIP[spine-3-site-2]}",
    "spine-4-site-2": "${SIP[spine-4-site-2]}",
    "spine-5-site-3": "${SIP[spine-5-site-3]}",
    "spine-6-site-3": "${SIP[spine-6-site-3]}",
}
site = {
    "spine-1-site-1": 1, "spine-2-site-1": 1,
    "spine-3-site-2": 2, "spine-4-site-2": 2,
    "spine-5-site-3": 3, "spine-6-site-3": 3,
}
hdr = '''apiVersion: protocols.eda.nokia.com/v2
kind: DefaultBGPGroup
metadata:
  name: bgpgroup-ibgp-evpn-rr-rr
  namespace: clab-3-site-bl-spine
spec:
  client: false
  ipv4Unicast:
    enabled: false
  ipv6Unicast:
    enabled: false
  l2VPNEVPN:
    enabled: true
  localAS:
    autonomousSystem: 65500
  peerAS:
    autonomousSystem: 65500
'''
peer = '''---
apiVersion: protocols.eda.nokia.com/v2
kind: DefaultBGPPeer
metadata:
  name: rr-rr-{a}-to-{b}
  namespace: clab-3-site-bl-spine
spec:
  client: false
  dynamicNeighbor: false
  group: bgpgroup-ibgp-evpn-rr-rr
  interface: {a}-system0
  interfaceKind: SystemInterface
  ipv4Unicast:
    enabled: false
  ipv6Unicast:
    enabled: false
  l2VPNEVPN:
    enabled: true
  localAS:
    autonomousSystem: 65500
  multiHopMaxHop: 16
  peerAS:
    autonomousSystem: 65500
  peerIP: {ip}
'''
chunks = [hdr]
for a in sip:
    for b, ip in sip.items():
        if a == b or site[a] == site[b]:
            continue
        chunks.append(peer.format(a=a, b=b, ip=ip))
Path("/tmp/wan-rr-rr-ibgp-option2-live.yaml").write_text("".join(chunks))
print("wrote", len(chunks) - 1, "RR-RR peers")
PY

echo '=== 6. Apply RR-RR iBGP EVPN ==='
kubectl apply -f /tmp/wan-rr-rr-ibgp-option2-live.yaml
echo 'waiting RR-RR Established (expect 24)...'
for i in $(seq 1 36); do
  est=$(kubectl -n eda-system exec "$TB" -- edactl get defaultbgppeer -n "$NS" 2>/dev/null \
    | grep -cE 'rr-rr-.*Established' || true)
  echo "  rr-rr Established=$est / 24 ($i)"
  [ "${est:-0}" -ge 24 ] && break
  sleep 10
done

echo '=== 7. ESI LAGs ==='
kubectl -n "$NS" delete interface \
  leaf-1-site-1-ethernet-1-5 \
  leaf-2-site-1-ethernet-1-6 \
  leaf-3-site-2-ethernet-1-5 \
  leaf-4-site-2-ethernet-1-6 \
  leaf-5-site-3-ethernet-1-5 \
  leaf-6-site-3-ethernet-1-6 --ignore-not-found --wait=false
kubectl apply -f /tmp/edge-mh-lags.yaml
for i in $(seq 1 24); do
  kubectl -n "$NS" get interface lag-client-1-site-1 lag-client-3-site-2 lag-client-5-site-3 \
    -o custom-columns='NAME:.metadata.name,MH:.spec.lag.multihoming.mode,OPER:.status.operationalState' --no-headers
  lag1=$(kubectl -n "$NS" get interface lag-client-1-site-1 -o jsonpath='{.status.operationalState}' 2>/dev/null || true)
  lag3=$(kubectl -n "$NS" get interface lag-client-3-site-2 -o jsonpath='{.status.operationalState}' 2>/dev/null || true)
  lag5=$(kubectl -n "$NS" get interface lag-client-5-site-3 -o jsonpath='{.status.operationalState}' 2>/dev/null || true)
  [ "$lag1" = Up ] && [ "$lag3" = Up ] && [ "$lag5" = Up ] && break
  sleep 5
done

echo '=== 8. Stretched L2 VNET ==='
kubectl apply -f /tmp/vnet-l2-mh-3-site.yaml
for i in $(seq 1 24); do
  st=$(kubectl -n "$NS" get virtualnetwork vnet-l2 -o jsonpath='{.status.operationalState}' 2>/dev/null || true)
  echo "  vnet-l2=$st ($i)"
  [ "$st" = Up ] || [ "$st" = Degraded ] && break
  sleep 10
done

echo '=== 9. L2 host IPs on MH clients (same subnet, no GW) ==='
docker exec client-1-site-1 ip address add 172.16.100.1/24 dev bond0 2>/dev/null || true
docker exec client-3-site-2 ip address add 172.16.100.3/24 dev bond0 2>/dev/null || true
docker exec client-5-site-3 ip address add 172.16.100.5/24 dev bond0 2>/dev/null || true

echo '=== done ==='
kubectl -n "$NS" get fabric,virtualnetwork,isl
kubectl -n "$NS" get interface | grep -E 'lag-client' || true
echo "system IPs: ${SIP[*]}"
echo DONE
