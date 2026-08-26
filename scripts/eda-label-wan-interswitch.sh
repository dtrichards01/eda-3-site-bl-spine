#!/bin/bash
# Identify site-to-site (WAN) TopoLinks / Interface CRs.
# Does NOT change eda.nokia.com/role=interSwitch (Option 1 Fabric still selects that).
# ID label: eda.nokia.com/isl=wan-interSwitch — not referenced by Fabric CRs today.
set -euo pipefail
NS=clab-3-site-bl-spine
WAN_LINKS=(
  spine-1-site-1-e1-1-c5-1-spine-3-site-2-e1-1-c5-1
  spine-1-site-1-e1-1-c6-1-spine-4-site-2-e1-1-c6-1
  spine-1-site-1-e1-1-c7-1-spine-5-site-3-e1-1-c5-1
  spine-1-site-1-e1-1-c8-1-spine-6-site-3-e1-1-c6-1
  spine-2-site-1-e1-1-c5-1-spine-3-site-2-e1-1-c6-1
  spine-2-site-1-e1-1-c6-1-spine-4-site-2-e1-1-c5-1
  spine-2-site-1-e1-1-c7-1-spine-5-site-3-e1-1-c6-1
  spine-2-site-1-e1-1-c8-1-spine-6-site-3-e1-1-c5-1
  spine-3-site-2-e1-1-c7-1-spine-5-site-3-e1-1-c7-1
  spine-3-site-2-e1-1-c8-1-spine-6-site-3-e1-1-c8-1
  spine-4-site-2-e1-1-c7-1-spine-5-site-3-e1-1-c8-1
  spine-4-site-2-e1-1-c8-1-spine-6-site-3-e1-1-c7-1
)
echo "=== label ${#WAN_LINKS[@]} WAN TopoLinks isl=wan-interSwitch ==="
kubectl -n "$NS" label topolink "${WAN_LINKS[@]}" eda.nokia.com/isl=wan-interSwitch --overwrite

echo '=== label WAN Interface CRs (spine c5-c8) ==='
ifaces=$(kubectl -n "$NS" get interface -o name | grep -E 'spine-.*ethernet-1-a-[5678]-1$' || true)
if [ -z "$ifaces" ]; then
  echo '  no matching Interface CRs'
  exit 0
fi
echo "$ifaces"
kubectl -n "$NS" label $ifaces eda.nokia.com/isl=wan-interSwitch --overwrite

echo '=== WAN topolinks ==='
kubectl -n "$NS" get topolink -l eda.nokia.com/isl=wan-interSwitch --no-headers
echo DONE
