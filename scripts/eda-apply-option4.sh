#!/bin/bash
# Option 4: tear down Option 2 (site Fabrics + RR-RR) or Option 3, relabel, apply leaf+BL eBGP UL/OL.
# Run on k0r4. YAML expected in /tmp.
set -euo pipefail
NS=clab-3-site-bl-spine
TB=$(kubectl -n eda-system get pods -l eda.nokia.com/app=eda-toolbox -o jsonpath='{.items[0].metadata.name}')

echo '=== delete Option 2 RR-RR + WAN ISLs + site Fabrics ==='
kubectl -n "$NS" delete -f /tmp/wan-rr-rr-ibgp-option2.yaml --ignore-not-found --wait=false || true
kubectl -n "$NS" delete -f /tmp/wan-rr-rr-ibgp-option2-live.yaml --ignore-not-found --wait=false || true
# leftover peers if YAML names differ from live
kubectl -n "$NS" get defaultbgppeer -o name 2>/dev/null | grep rr-rr | xargs -r kubectl -n "$NS" delete --wait=false || true
kubectl -n "$NS" delete defaultbgpgroup bgpgroup-ibgp-evpn-rr-rr --ignore-not-found --wait=false || true
kubectl -n "$NS" delete isl -l eda.nokia.com/isl=wan-interSwitch --ignore-not-found --wait=true --timeout=180s || true
kubectl -n "$NS" delete defaultbgpgroup bgpgroup-ebgp-wan-interswitch --ignore-not-found --wait=false || true
kubectl -n "$NS" delete fabric fabric-site-1 fabric-site-2 fabric-site-3 --ignore-not-found --wait=true --timeout=180s || true

echo '=== delete Option 3 Configlets + leftover Fabrics ==='
kubectl -n "$NS" delete configlet --all --ignore-not-found --wait=true --timeout=120s || true
kubectl -n "$NS" delete fabric 3-site-bl-spine --ignore-not-found --wait=true --timeout=180s || true
kubectl -n "$NS" delete fabric fabric-option4-bl-wan --ignore-not-found --wait=true --timeout=180s || true
sleep 8

echo '=== relabel ==='
sed -i 's/\r$//' /tmp/eda-label-option4-wan.sh
bash /tmp/eda-label-option4-wan.sh

echo '=== apply Option 4 Fabric ==='
kubectl apply -f /tmp/fabric-option4-bl-wan.yaml
echo 'waiting for Fabric Up...'
for i in $(seq 1 48); do
  st=$(kubectl -n "$NS" get fabric fabric-option4-bl-wan -o jsonpath='{.status.operationalState}' 2>/dev/null || true)
  echo "  fabric=$st ($i)"
  [ "$st" = Up ] && break
  sleep 10
done

echo '=== fabric status (roles + ASNs) ==='
kubectl -n "$NS" get fabric fabric-option4-bl-wan -o jsonpath='leafs={.status.leafNodes}{"\n"}bls={.status.borderLeafNodes}{"\n"}spines={.status.spineNodes}{"\n"}oper={.status.operationalState}{"\n"}'

echo '=== derived BGP groups ==='
kubectl -n eda-system exec "$TB" -- edactl get defaultbgpgroup -n "$NS" 2>&1 | head -40

echo '=== L2 service: delete vnet-1, apply vnet-l2 ==='
kubectl -n "$NS" delete virtualnetwork vnet-1 --ignore-not-found --wait=true --timeout=120s || true
# drop leftover L3 selectors so Null LAGs are L2-only
kubectl -n "$NS" label interface \
  leaf-2-site-1-ethernet-1-5 leaf-4-site-2-ethernet-1-5 leaf-6-site-3-ethernet-1-5 \
  eda.nokia.com/vnet-1- --overwrite 2>/dev/null || true
kubectl apply -f /tmp/vnet-l2-mh-3-site.yaml
echo 'waiting for vnet-l2...'
for i in $(seq 1 24); do
  st=$(kubectl -n "$NS" get virtualnetwork vnet-l2 -o jsonpath='{.status.operationalState}' 2>/dev/null || true)
  echo "  vnet-l2=$st ($i)"
  [ "$st" = Up ] && break
  sleep 8
done

echo '=== fabric / vnet / configlet ==='
kubectl -n "$NS" get fabric,virtualnetwork,configlet
echo DONE
