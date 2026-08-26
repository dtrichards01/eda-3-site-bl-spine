#!/bin/bash
# Revert Option 2 (three Fabrics + WAN ISLs + RR-RR) to one Fabric eBGP UL+OL
# plus SROS Configlet next-hop-unchanged evpn.
# Run on k0r4. YAML expected in /tmp (copy from Documents/eda-3-site-bl-spine/clab/).
set -euo pipefail
NS=clab-3-site-bl-spine
TB=$(kubectl -n eda-system get pods -l eda.nokia.com/app=eda-toolbox -o jsonpath='{.items[0].metadata.name}')

echo '=== delete Option 2 RR-RR + WAN ISLs + site Fabrics ==='
kubectl -n "$NS" delete -f /tmp/wan-rr-rr-ibgp-option2.yaml --ignore-not-found --wait=false || true
kubectl -n "$NS" delete defaultbgpgroup bgpgroup-ibgp-evpn-rr-rr --ignore-not-found --wait=false || true
kubectl -n "$NS" delete isl -l eda.nokia.com/isl=wan-interSwitch --ignore-not-found --wait=true --timeout=180s || true
kubectl -n "$NS" delete defaultbgpgroup bgpgroup-ebgp-wan-interswitch --ignore-not-found --wait=false || true
kubectl -n "$NS" delete fabric fabric-site-1 fabric-site-2 fabric-site-3 --wait=true --timeout=180s || true
sleep 8

echo '=== apply single Fabric eBGP UL+OL ==='
kubectl apply -f /tmp/fabric-3-site-bl-spine-ebgp-ol.yaml
echo 'waiting for Fabric Up...'
for i in $(seq 1 36); do
  st=$(kubectl -n "$NS" get fabric 3-site-bl-spine -o jsonpath='{.status.operationalState}' 2>/dev/null || true)
  echo "  fabric=$st"
  [ "$st" = Up ] && break
  sleep 10
done

echo '=== derived eBGP groups ==='
kubectl -n eda-system exec "$TB" -- edactl get defaultbgpgroup -n "$NS" 2>&1 | grep -E 'NAME|ebgp|ibgp' || true
GRP=$(kubectl -n eda-system exec "$TB" -- edactl get defaultbgpgroup -n "$NS" -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{end}' 2>/dev/null | grep -E '^bgpgroup-ebgp-3-site' | head -1 || true)
echo "detected_group=${GRP:-unset}"
if [ -n "${GRP:-}" ] && [ "$GRP" != "bgpgroup-ebgp-3-site-bl-spine" ]; then
  echo "patching Configlet group-name to $GRP"
  sed -i "s/bgpgroup-ebgp-3-site-bl-spine/$GRP/g" /tmp/configlet-sros-evpn-nh-unchanged.yaml
fi

echo '=== apply Configlet ==='
kubectl apply -f /tmp/configlet-sros-evpn-nh-unchanged.yaml
for i in $(seq 1 18); do
  kubectl -n "$NS" get configlet sros-evpn-nh-unchanged -o custom-columns='NAME:.metadata.name,OPER:.status.operationalState' --no-headers 2>/dev/null || true
  st=$(kubectl -n "$NS" get configlet sros-evpn-nh-unchanged -o jsonpath='{.status.operationalState}' 2>/dev/null || true)
  [ "$st" = Up ] && break
  sleep 5
done

echo '=== fabric / vnet / configlet ==='
kubectl -n "$NS" get fabric,virtualnetwork,configlet
echo DONE
