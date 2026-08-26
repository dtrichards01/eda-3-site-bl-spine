#!/bin/bash
# Option 2: site labels, replace one Fabric with three local-RR Fabrics.
# Run on k0r4. YAML: /tmp/fabrics-option2-per-site.yaml
set -euo pipefail
NS=clab-3-site-bl-spine

echo '=== TopoNode site labels ==='
kubectl -n "$NS" label toponode leaf-1-site-1 leaf-2-site-1 spine-1-site-1 spine-2-site-1 \
  eda.nokia.com/site=site-1 --overwrite
kubectl -n "$NS" label toponode leaf-3-site-2 leaf-4-site-2 spine-3-site-2 spine-4-site-2 \
  eda.nokia.com/site=site-2 --overwrite
kubectl -n "$NS" label toponode leaf-5-site-3 leaf-6-site-3 spine-5-site-3 spine-6-site-3 \
  eda.nokia.com/site=site-3 --overwrite

echo '=== intra-site TopoLinks site= (not WAN) ==='
S1=(
  leaf-1-site-1-e1-1-spine-1-site-1-e1-1-c1-1
  leaf-1-site-1-e1-2-spine-2-site-1-e1-1-c1-1
  leaf-1-site-1-e1-3-spine-1-site-1-e1-1-c9-1
  leaf-1-site-1-e1-4-spine-2-site-1-e1-1-c9-1
  leaf-2-site-1-e1-1-spine-1-site-1-e1-1-c2-1
  leaf-2-site-1-e1-2-spine-2-site-1-e1-1-c2-1
  leaf-2-site-1-e1-3-spine-1-site-1-e1-1-c10-1
  leaf-2-site-1-e1-4-spine-2-site-1-e1-1-c10-1
  spine-1-site-1-e1-1-c3-1-spine-2-site-1-e1-1-c3-1
  spine-1-site-1-e1-1-c4-1-spine-2-site-1-e1-1-c4-1
)
S2=(
  leaf-3-site-2-e1-1-spine-3-site-2-e1-1-c1-1
  leaf-3-site-2-e1-2-spine-4-site-2-e1-1-c1-1
  leaf-3-site-2-e1-3-spine-3-site-2-e1-1-c9-1
  leaf-3-site-2-e1-4-spine-4-site-2-e1-1-c9-1
  leaf-4-site-2-e1-1-spine-3-site-2-e1-1-c2-1
  leaf-4-site-2-e1-2-spine-4-site-2-e1-1-c2-1
  leaf-4-site-2-e1-3-spine-3-site-2-e1-1-c10-1
  leaf-4-site-2-e1-4-spine-4-site-2-e1-1-c10-1
  spine-3-site-2-e1-1-c3-1-spine-4-site-2-e1-1-c3-1
  spine-3-site-2-e1-1-c4-1-spine-4-site-2-e1-1-c4-1
)
S3=(
  leaf-5-site-3-e1-1-spine-5-site-3-e1-1-c1-1
  leaf-5-site-3-e1-2-spine-6-site-3-e1-1-c1-1
  leaf-5-site-3-e1-3-spine-5-site-3-e1-1-c9-1
  leaf-5-site-3-e1-4-spine-6-site-3-e1-1-c9-1
  leaf-6-site-3-e1-1-spine-5-site-3-e1-1-c2-1
  leaf-6-site-3-e1-2-spine-6-site-3-e1-1-c2-1
  leaf-6-site-3-e1-3-spine-5-site-3-e1-1-c10-1
  leaf-6-site-3-e1-4-spine-6-site-3-e1-1-c10-1
  spine-5-site-3-e1-1-c3-1-spine-6-site-3-e1-1-c3-1
  spine-5-site-3-e1-1-c4-1-spine-6-site-3-e1-1-c4-1
)
kubectl -n "$NS" label topolink "${S1[@]}" eda.nokia.com/site=site-1 --overwrite
kubectl -n "$NS" label topolink "${S2[@]}" eda.nokia.com/site=site-2 --overwrite
kubectl -n "$NS" label topolink "${S3[@]}" eda.nokia.com/site=site-3 --overwrite

echo '=== delete Option 1 Fabric ==='
kubectl -n "$NS" delete fabric 3-site-bl-spine --wait=true --timeout=120s || true
sleep 5

echo '=== apply three site Fabrics ==='
kubectl apply -f /tmp/fabrics-option2-per-site.yaml

echo '=== wait Fabric Up ==='
for i in $(seq 1 36); do
  kubectl -n "$NS" get fabric -o custom-columns='NAME:.metadata.name,OPER:.status.operationalState' --no-headers
  n=$(kubectl -n "$NS" get fabric -o jsonpath='{range .items[*]}{.status.operationalState}{"\n"}{end}' | grep -c '^Up$' || true)
  [ "$n" = 3 ] && break
  sleep 10
done

echo '=== fabrics / vnet ==='
kubectl -n "$NS" get fabric,virtualnetwork
echo DONE
