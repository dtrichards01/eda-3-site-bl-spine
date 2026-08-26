#!/bin/bash
# Clos labels used by Option 1 / Option 3. Inverse of eda-label-option4-wan.sh.
# D5s: role=borderleaf. SR-1s: role=spine. Fabric ISLs: role=interSwitch.
# Keeps eda.nokia.com/isl=wan-interSwitch on WAN (ID only).
set -euo pipefail
NS=clab-3-site-bl-spine

echo '=== TopoNode roles: D5=borderleaf, SR-1=spine ==='
kubectl -n "$NS" label toponode \
  leaf-1-site-1 leaf-2-site-1 leaf-3-site-2 leaf-4-site-2 leaf-5-site-3 leaf-6-site-3 \
  eda.nokia.com/role=borderleaf --overwrite
kubectl -n "$NS" label toponode \
  spine-1-site-1 spine-2-site-1 spine-3-site-2 spine-4-site-2 spine-5-site-3 spine-6-site-3 \
  eda.nokia.com/role=spine --overwrite

echo '=== TopoLinks role=interSwitch (was wanEdge/wanCore) ==='
LINKS=$(kubectl -n "$NS" get topolink -o jsonpath='{range .items[*]}{.metadata.name}{"\n"}{end}' \
  | grep -E '^(leaf-|spine-)' || true)
echo "$LINKS"
# shellcheck disable=SC2086
kubectl -n "$NS" label topolink $LINKS eda.nokia.com/role=interSwitch --overwrite

echo '=== Interface CRs role=interSwitch (fabric ports only) ==='
IFACES=$(kubectl -n "$NS" get interface -o name \
  | grep -E 'leaf-.*ethernet-1-[1234]$|spine-.*ethernet-1' || true)
echo "$IFACES"
if [ -n "$IFACES" ]; then
  kubectl -n "$NS" label $IFACES eda.nokia.com/role=interSwitch --overwrite
fi

echo '=== nodes ==='
kubectl -n "$NS" get toponode -L eda.nokia.com/role
echo -n 'interSwitch topolinks '
kubectl -n "$NS" get topolink -l eda.nokia.com/role=interSwitch --no-headers | wc -l
echo DONE
