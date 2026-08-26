#!/bin/bash
# Option 3 from Option 4: SROS back to spine, one Fabric eBGP UL+OL.
# Does NOT apply a Configlet — baseline first, then a separate Configlet trial.
# Run on k0r4. YAML expected in /tmp.
set -euo pipefail
NS=clab-3-site-bl-spine
TB=$(kubectl -n eda-system get pods -l eda.nokia.com/app=eda-toolbox -o jsonpath='{.items[0].metadata.name}')

echo '=== delete Option 4 Fabric + any SROS Configlets ==='
kubectl -n "$NS" delete configlet --all --ignore-not-found --wait=true --timeout=120s || true
kubectl -n "$NS" delete fabric fabric-option4-bl-wan --ignore-not-found --wait=true --timeout=180s || true
kubectl -n "$NS" delete fabric 3-site-bl-spine --ignore-not-found --wait=true --timeout=180s || true
sleep 8

echo '=== relabel Clos (borderleaf/spine/interSwitch) ==='
sed -i 's/\r$//' /tmp/eda-label-option3-spine.sh
bash /tmp/eda-label-option3-spine.sh

echo '=== apply Option 3 Fabric (eBGP UL+OL, SROS=spine) ==='
kubectl apply -f /tmp/fabric-3-site-bl-spine-ebgp-ol.yaml
echo 'waiting for Fabric Up...'
for i in $(seq 1 48); do
  st=$(kubectl -n "$NS" get fabric 3-site-bl-spine -o jsonpath='{.status.operationalState}' 2>/dev/null || true)
  echo "  fabric=$st ($i)"
  [ "$st" = Up ] && break
  sleep 10
done

echo '=== fabric ASNs ==='
kubectl -n "$NS" get fabric 3-site-bl-spine -o jsonpath='bls={.status.borderLeafNodes}{"\n"}spines={.status.spineNodes}{"\n"}leafs={.status.leafNodes}{"\n"}oper={.status.operationalState}{"\n"}'

echo '=== derived BGP groups ==='
kubectl -n eda-system exec "$TB" -- edactl get defaultbgpgroup -n "$NS" 2>&1 | head -20
echo '=== vnet / fabric / configlet ==='
kubectl -n "$NS" get fabric,virtualnetwork,configlet
echo DONE
