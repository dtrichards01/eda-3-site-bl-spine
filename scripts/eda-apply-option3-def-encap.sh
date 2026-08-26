#!/bin/bash
# Option 3: default-recv EVPN encap vxlan on SROS spines.
# Run on k0r4. YAML in /tmp.
set -euo pipefail
NS=clab-3-site-bl-spine
echo '=== apply Configlet sros-evpn-def-encap-vxlan ==='
kubectl apply -f /tmp/configlet-sros-evpn-def-encap-vxlan.yaml
for i in $(seq 1 24); do
  kubectl -n "$NS" get configlet sros-evpn-def-encap-vxlan -o custom-columns='NAME:.metadata.name,OPER:.status.operationalState' --no-headers 2>/dev/null || true
  st=$(kubectl -n "$NS" get configlet sros-evpn-def-encap-vxlan -o jsonpath='{.status.operationalState}' 2>/dev/null || true)
  [ "$st" = Up ] && break
  [ "$st" = Degraded ] && break
  sleep 5
done
echo '=== status ==='
kubectl -n "$NS" get configlet sros-evpn-def-encap-vxlan -o yaml | sed -n '/^status:/,$p' | head -40
echo DONE
