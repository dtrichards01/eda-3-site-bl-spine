#!/bin/bash
# Datapath + remote EVPN Type-1 / Type-4 for stretched vnet-l2 AllActive MH.
# Run on k0r4. No PowerShell. tr -d '\r' first if copied from Windows.
set -uo pipefail
OUT=/tmp/eda-l2-rt14.txt
: > "$OUT"
log() { echo "$@" | tee -a "$OUT"; }

log "=== vnet / lag / fabric ==="
kubectl -n clab-3-site-bl-spine get virtualnetwork vnet-l2 fabric \
  -o custom-columns=KIND:.kind,NAME:.metadata.name,OPER:.status.operationalState --no-headers | tee -a "$OUT"
kubectl -n clab-3-site-bl-spine get interface lag-client-1-site-1 lag-client-3-site-2 lag-client-5-site-3 \
  -o custom-columns=NAME:.metadata.name,MH:.spec.lag.multihoming.mode,OPER:.status.operationalState --no-headers | tee -a "$OUT"

log ""
log "=== host L2 addrs ==="
for c in client-1-site-1 client-3-site-2 client-5-site-3; do
  log "-- $c --"
  docker exec "$c" ip -4 addr show bond0 | tee -a "$OUT"
done

log ""
log "=== datapath ping 172.16.100.x (5 packets) ==="
ping_one() {
  local src=$1 dst=$2
  local r
  r=$(docker exec "$src" ping -c 5 -W 2 "$dst" 2>&1 | tail -2)
  log "  $src -> $dst"
  log "    $r"
  echo "$r" | grep -q "0% packet loss" && return 0
  return 1
}
fail=0
ping_one client-1-site-1 172.16.100.3 || fail=1
ping_one client-1-site-1 172.16.100.5 || fail=1
ping_one client-3-site-2 172.16.100.1 || fail=1
ping_one client-3-site-2 172.16.100.5 || fail=1
ping_one client-5-site-3 172.16.100.1 || fail=1
ping_one client-5-site-3 172.16.100.3 || fail=1
log "DATAPATH_FAIL=$fail"

log ""
log "=== leaf system IPs ==="
TB=$(kubectl -n eda-system get pods -l eda.nokia.com/app=eda-toolbox -o jsonpath='{.items[0].metadata.name}')
declare -A LIP
for n in leaf-1-site-1 leaf-2-site-1 leaf-3-site-2 leaf-4-site-2 leaf-5-site-3 leaf-6-site-3; do
  ip=$(kubectl -n eda-system exec "$TB" -- edactl get defaultrouter "router-${n}" -n clab-3-site-bl-spine -o yaml \
    | awk '/^[[:space:]]*routerID:/{print $2; exit}')
  LIP[$n]=$ip
  log "  $n $ip"
done
S1="${LIP[leaf-1-site-1]} ${LIP[leaf-2-site-1]}"
S2="${LIP[leaf-3-site-2]} ${LIP[leaf-4-site-2]}"
S3="${LIP[leaf-5-site-3]} ${LIP[leaf-6-site-3]}"
log "  site-1 VTEPs: $S1"
log "  site-2 VTEPs: $S2"
log "  site-3 VTEPs: $S3"

rt_dump() {
  local node=$1 typ=$2
  docker exec "$node" sr_cli -e "show network-instance default protocols bgp routes evpn route-type $typ" 2>/dev/null \
    || docker exec "$node" sr_cli "show network-instance default protocols bgp routes evpn route-type $typ"
}

summarize_nh() {
  local node=$1 typ=$2 local_vteps=$3
  local dump=/tmp/rt-${node}-t${typ}.txt
  rt_dump "$node" "$typ" > "$dump" 2>&1
  log "---- $node RT-$typ (file $dump) ----"
  # SRL tables: Next-Hop / next-hop / 11.0.0.x
  grep -E "11\.0\.0\.|Next-hop|next-hop|ESI|esi|VNI|vni|Tag|Route Dist" "$dump" | head -80 | tee -a "$OUT"
  local nhs
  nhs=$(grep -oE '11\.0\.0\.[0-9]+' "$dump" | sort -u | tr '\n' ' ')
  log "  unique NH: $nhs"
  local remote=0
  for ip in $nhs; do
    echo " $local_vteps " | grep -q " $ip " && continue
    remote=1
    log "  REMOTE_NH $ip"
  done
  if [ "$remote" = 1 ]; then
    log "  RESULT $node RT-$typ REMOTE_YES"
  else
    log "  RESULT $node RT-$typ REMOTE_NO"
  fi
}

log ""
log "=== EVPN Type-1 / Type-4 per site (one PE each; remote = NH not local VTEPs) ==="
summarize_nh leaf-1-site-1 1 "$S1"
summarize_nh leaf-1-site-1 4 "$S1"
summarize_nh leaf-3-site-2 1 "$S2"
summarize_nh leaf-3-site-2 4 "$S2"
summarize_nh leaf-5-site-3 1 "$S3"
summarize_nh leaf-5-site-3 4 "$S3"

log ""
log "=== also pair leaves RT-4 unique NH ==="
summarize_nh leaf-2-site-1 4 "$S1"
summarize_nh leaf-4-site-2 4 "$S2"
summarize_nh leaf-6-site-3 4 "$S3"

log ""
log "DONE fail=$fail full log $OUT"
cat "$OUT"
