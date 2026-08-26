#!/bin/bash
# Option 4: tear down Option 3 Fabric+Configlet, relabel, apply leaf+BL eBGP UL/OL.
# Run on k0r4. YAML expected in /tmp.
set -euo pipefail
NS=clab-3-site-bl-spine
TB=$(kubectl -n eda-system get pods -l eda.nokia.com/app=eda-toolbox -o jsonpath='{.items[0].metadata.name}')

echo '=== delete Option 3 Configlets + Fabric ==='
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

echo '=== vnet ==='
kubectl -n "$NS" get fabric,virtualnetwork,configlet
echo DONE
