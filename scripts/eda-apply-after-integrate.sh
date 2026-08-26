#!/bin/bash
# Run ON k0r4 after clab-connector integrate.
# YAML files expected in /tmp (copy from Documents/eda-3-site-bl-spine/clab/).
# WARNING: this script still applies Option 1 (one Fabric 3-site-bl-spine).
# Live lab is Option 2 (three site Fabrics + wan-interSwitch ISLs + RR-RR).
# Do not run this against the live Option 2 cluster unless reverting.
set -euo pipefail
NS=clab-3-site-bl-spine

echo '=== relabel toponodes (connector leaf/backbone -> borderleaf/spine) ==='
kubectl -n "$NS" label toponode \
  leaf-1-site-1 leaf-2-site-1 leaf-3-site-2 leaf-4-site-2 leaf-5-site-3 leaf-6-site-3 \
  eda.nokia.com/role=borderleaf --overwrite
kubectl -n "$NS" label toponode \
  spine-1-site-1 spine-2-site-1 spine-3-site-2 spine-4-site-2 spine-5-site-3 spine-6-site-3 \
  eda.nokia.com/role=spine --overwrite

echo '=== identify WAN TopoLinks (isl=wan-interSwitch; keep role=interSwitch) ==='
bash "$(dirname "$0")/eda-label-wan-interswitch.sh" || true

echo '=== apply Fabric ==='
kubectl apply -f /tmp/fabric-3-site-bl-spine.yaml
echo 'waiting for Fabric Up...'
for i in $(seq 1 24); do
  st=$(kubectl -n "$NS" get fabric 3-site-bl-spine -o jsonpath='{.status.operationalState}' 2>/dev/null || true)
  echo "  fabric=$st"
  [ "$st" = Up ] && break
  sleep 10
done

echo '=== delete LAG-member standalone Interface CRs ==='
kubectl -n "$NS" delete interface \
  leaf-1-site-1-ethernet-1-5 \
  leaf-2-site-1-ethernet-1-6 \
  leaf-3-site-2-ethernet-1-5 \
  leaf-4-site-2-ethernet-1-6 \
  leaf-5-site-3-ethernet-1-5 \
  leaf-6-site-3-ethernet-1-6 --ignore-not-found --wait=false

echo '=== apply ESI LAGs ==='
kubectl apply -f /tmp/edge-mh-lags.yaml
for i in $(seq 1 18); do
  kubectl -n "$NS" get interface lag-client-1-site-1 lag-client-3-site-2 lag-client-5-site-3 \
    -o custom-columns='NAME:.metadata.name,MH:.spec.lag.multihoming.mode,OPER:.status.operationalState' --no-headers
  lag1=$(kubectl -n "$NS" get interface lag-client-1-site-1 -o jsonpath='{.status.operationalState}' 2>/dev/null || true)
  lag3=$(kubectl -n "$NS" get interface lag-client-3-site-2 -o jsonpath='{.status.operationalState}' 2>/dev/null || true)
  lag5=$(kubectl -n "$NS" get interface lag-client-5-site-3 -o jsonpath='{.status.operationalState}' 2>/dev/null || true)
  [ "$lag1" = Up ] && [ "$lag3" = Up ] && [ "$lag5" = Up ] && break
  sleep 5
done

echo '=== label single-home e1-5 (LAG CRs already carry vnet labels) ==='
kubectl -n "$NS" label interface leaf-2-site-1-ethernet-1-5 eda.nokia.com/vnet-1=vlan-bd-1 --overwrite
kubectl -n "$NS" label interface leaf-4-site-2-ethernet-1-5 eda.nokia.com/vnet-1=vlan-bd-2 --overwrite
kubectl -n "$NS" label interface leaf-6-site-3-ethernet-1-5 eda.nokia.com/vnet-1=vlan-bd-3 --overwrite

echo '=== apply vnet-1 ==='
kubectl apply -f /tmp/vnet-1-3-site-bl-spine.yaml
for i in $(seq 1 18); do
  st=$(kubectl -n "$NS" get virtualnetwork vnet-1 -o jsonpath='{.status.operationalState}' 2>/dev/null || true)
  echo "  vnet=$st"
  [ "$st" = Up ] && break
  sleep 10
done

echo '=== client /16 via IRB (deploy exec often no-ops) ==='
docker exec client-1-site-1 ip route add 172.16.0.0/16 via 172.16.11.254 2>/dev/null || true
docker exec client-2-site-1 ip route add 172.16.0.0/16 via 172.16.11.254 2>/dev/null || true
docker exec client-3-site-2 ip route add 172.16.0.0/16 via 172.16.12.254 2>/dev/null || true
docker exec client-4-site-2 ip route add 172.16.0.0/16 via 172.16.12.254 2>/dev/null || true
docker exec client-5-site-3 ip route add 172.16.0.0/16 via 172.16.13.254 2>/dev/null || true
docker exec client-6-site-3 ip route add 172.16.0.0/16 via 172.16.13.254 2>/dev/null || true

echo '=== done. Fabric / VNET / LAG ==='
kubectl -n "$NS" get fabric,virtualnetwork
kubectl -n "$NS" get interface | grep -E 'lag-client|ethernet-1-5'
echo 'Next: bash eda-f0-baseline.sh'
