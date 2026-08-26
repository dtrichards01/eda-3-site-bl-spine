#!/bin/bash
# Option 3 follow-up: enable-rr-vpn-forwarding on SROS spines.
# inter-as-vpn is already true from the eBGP-OL spine template (2026-08-26
# baseline) and Type-5 NH was still the spine. This is the Internal/RR
# counterpart. Run on k0r4. YAML expected in /tmp.
set -euo pipefail
NS=clab-3-site-bl-spine

echo '=== apply Configlet sros-evpn-rr-vpn-fwd ==='
kubectl apply -f /tmp/configlet-sros-evpn-rr-vpn-fwd.yaml
for i in $(seq 1 24); do
  kubectl -n "$NS" get configlet sros-evpn-rr-vpn-fwd -o custom-columns='NAME:.metadata.name,OPER:.status.operationalState' --no-headers 2>/dev/null || true
  st=$(kubectl -n "$NS" get configlet sros-evpn-rr-vpn-fwd -o jsonpath='{.status.operationalState}' 2>/dev/null || true)
  [ "$st" = Up ] && break
  [ "$st" = Degraded ] && break
  sleep 5
done

echo '=== configlet status / endpoints ==='
kubectl -n "$NS" get configlet sros-evpn-rr-vpn-fwd -o yaml | sed -n '/^status:/,$p' | head -80
echo DONE
