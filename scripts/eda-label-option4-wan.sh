#!/bin/bash
# Option 4 labels. Run on k0r4. Does not apply the Fabric.
# D5s: role=leaf. SR-1s: role=wan (Fabric borderLeafs).
# TopoLinks/Interfaces: wanEdge = leaf–SROS; wanCore = SROS–SROS.
set -euo pipefail
NS=clab-3-site-bl-spine

echo '=== TopoNode roles: D5=leaf, SR-1=wan ==='
kubectl -n "$NS" label toponode \
  leaf-1-site-1 leaf-2-site-1 leaf-3-site-2 leaf-4-site-2 leaf-5-site-3 leaf-6-site-3 \
  eda.nokia.com/role=leaf --overwrite
kubectl -n "$NS" label toponode \
  spine-1-site-1 spine-2-site-1 spine-3-site-2 spine-4-site-2 spine-5-site-3 spine-6-site-3 \
  eda.nokia.com/role=wan --overwrite

echo '=== TopoLinks wanEdge (leaf–SROS) ==='
EDGE_LINKS=$(kubectl -n "$NS" get topolink -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{end}' | grep '^leaf-' || true)
echo "$EDGE_LINKS"
# shellcheck disable=SC2086
kubectl -n "$NS" label topolink $EDGE_LINKS eda.nokia.com/role=wanEdge --overwrite

echo '=== TopoLinks wanCore (SROS–SROS intra + WAN) ==='
CORE_LINKS=$(kubectl -n "$NS" get topolink -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{end}' | grep '^spine-' || true)
echo "$CORE_LINKS"
# shellcheck disable=SC2086
kubectl -n "$NS" label topolink $CORE_LINKS eda.nokia.com/role=wanCore --overwrite

echo '=== Interface CRs wanEdge ==='
EDGE_IF=$(kubectl -n "$NS" get interface -o name | grep -E 'leaf-.*ethernet-1-[1234]$|spine-.*ethernet-1-1-1$|spine-.*ethernet-1-a-[29]-1$|spine-.*ethernet-1-a-10-1$' || true)
echo "$EDGE_IF"
if [ -n "$EDGE_IF" ]; then
  kubectl -n "$NS" label $EDGE_IF eda.nokia.com/role=wanEdge --overwrite
fi

echo '=== Interface CRs wanCore (c3/c4 + WAN c5-c8) ==='
CORE_IF=$(kubectl -n "$NS" get interface -o name | grep -E 'spine-.*ethernet-1-a-[345678]-1$' || true)
echo "$CORE_IF"
if [ -n "$CORE_IF" ]; then
  kubectl -n "$NS" label $CORE_IF eda.nokia.com/role=wanCore --overwrite
fi

echo '=== nodes ==='
kubectl -n "$NS" get toponode -L eda.nokia.com/role
echo '=== topolink roles ==='
echo -n 'wanEdge '; kubectl -n "$NS" get topolink -l eda.nokia.com/role=wanEdge --no-headers | wc -l
echo -n 'wanCore '; kubectl -n "$NS" get topolink -l eda.nokia.com/role=wanCore --no-headers | wc -l
echo DONE
