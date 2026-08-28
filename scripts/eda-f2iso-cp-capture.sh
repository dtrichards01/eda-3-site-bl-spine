#!/bin/bash
# F2iso CP: baseline vs leaf-1 isolated (e1-1..4 down, e1-5 UP). Always restore.
# SRL via docker sr_cli. SROS via ssh -tt stdin to admin@mgmt (not docker exec sh).
# Default WAIT=120 so overlay hold can drop; 30s is too short.
set +e
OUT=${OUT:-/tmp/eda-f2iso-cp.log}
L1=11.0.0.4
L2=11.0.0.3
WAIT=${WAIT:-20}

restore_uplinks() {
  echo "=== RESTORE leaf-1 e1-1..e1-4 ==="
  for i in 1 2 3 4; do
    docker exec leaf-1-site-1 ip link set e1-$i up >/dev/null 2>&1
  done
}
trap restore_uplinks EXIT

log() { echo "$@" | tee -a "$OUT"; }

srl() {
  docker exec "$1" sr_cli -e "$2" 2>/dev/null
}

# SROS MD-CLI is SSH to Timos mgmt (not docker exec sh). Password NokiaSros1!.
# ssh admin@ip 'cmd' fails (exec request failed). Pipe into -tt stdin instead.
ASK=/tmp/eda-sros-askpass.sh
cat > "$ASK" <<'EOF'
#!/bin/sh
echo 'NokiaSros1!'
EOF
chmod 700 "$ASK"

sros_ssh() {
  local ip=$1 cmd=$2
  printf '%s\n' 'environment more false' "$cmd" 'logout' | \
    DISPLAY=:0 SSH_ASKPASS="$ASK" SSH_ASKPASS_REQUIRE=force \
      ssh -tt -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null \
          -o ConnectTimeout=8 -o PreferredAuthentications=password \
          -o PubkeyAuthentication=no admin@"$ip" 2>/dev/null
}

dump_srl() {
  local n=$1 tag=$2
  log "---- SRL $n [$tag] neighbors ----"
  srl "$n" "show network-instance default protocols bgp neighbor" \
    | grep -E '11\.0\.0\.|established|idle|active|Peer-AS|default' | head -40 | tee -a "$OUT"
  # RT-1 EAD  RT-2 MAC/IP  RT-3 IMET (BUM)  RT-4 ES
  for t in 1 2 3 4; do
    local name
    case $t in
      1) name="T1-EAD" ;;
      2) name="T2-MACIP" ;;
      3) name="T3-IMET" ;;
      4) name="T4-ES" ;;
    esac
    local f=/tmp/f2iso-${tag}-${n}-rt${t}.txt
    srl "$n" "show network-instance default protocols bgp routes evpn route-type $t summary" >"$f" 2>&1
    local a b
    a=$(grep -c "$L1" "$f")
    b=$(grep -c "$L2" "$f")
    log "---- SRL $n [$tag] $name  count_$L1=$a count_$L2=$b ----"
    grep -E "$L1|$L2|esi|ESI|used|Tag|Next-hop|172.16.100|IMET|inclusive" "$f" | head -50 | tee -a "$OUT"
  done
  log "  T3-IMET note: after isolate, remote PEs should drop $L1 from the BUM list; $L2 should remain"
}

dump_sros() {
  local name=$1 ip=$2 tag=$3
  log "---- SROS $name ($ip) [$tag] ----"
  # auto-disc=T1  mac=T2  incl-mcast=T3 IMET  eth-seg=T4
  for cmd in \
      "show router bgp routes evpn auto-disc" \
      "show router bgp routes evpn mac" \
      "show router bgp routes evpn incl-mcast" \
      "show router bgp routes evpn eth-seg"
  do
    local f=/tmp/f2iso-${tag}-${name}-$(echo "$cmd" | awk '{print $NF}').txt
    sros_ssh "$ip" "$cmd" >"$f" 2>&1
    local a b
    a=$(grep -c "$L1" "$f")
    b=$(grep -c "$L2" "$f")
    log "  {$cmd} count_$L1=$a count_$L2=$b file=$f"
    grep -E "$L1|$L2|ESI|Flag |Routes :|No Matching|IMET|mcast" "$f" | head -40 | tee -a "$OUT"
  done
}

phase() {
  local tag=$1
  log ""
  log "########## PHASE $tag $(date -Iseconds) ##########"
  log "---- leaf-1 links ----"
  docker exec leaf-1-site-1 ip -br link | grep -E '^e1-' | tee -a "$OUT"
  log "---- c1 bond MAC ----"
  docker exec client-1-site-1 cat /sys/class/net/bond0/address | tee -a "$OUT"
  log "---- pings (c3/c5->c1 may FAIL from host hash) ----"
  for pair in "client-1-site-1 172.16.100.3" "client-1-site-1 172.16.100.5" \
              "client-3-site-2 172.16.100.1" "client-3-site-2 172.16.100.5" \
              "client-5-site-3 172.16.100.1" "client-5-site-3 172.16.100.3"; do
    set -- $pair
    r=$(docker exec "$1" ping -c 3 -W 2 "$2" 2>&1 | tail -1)
    log "  $1 -> $2 : $r"
  done
  dump_srl leaf-1-site-1 "$tag"
  dump_srl leaf-2-site-1 "$tag"
  dump_srl leaf-3-site-2 "$tag"
  dump_sros spine-1-site-1 172.55.10.201 "$tag"
  dump_sros spine-2-site-1 172.55.10.202 "$tag"
  dump_sros spine-3-site-2 172.55.10.203 "$tag"
  dump_sros spine-4-site-2 172.55.10.204 "$tag"
}

: > "$OUT"
log "F2iso CP $(date -Iseconds) L1=$L1 L2=$L2 WAIT=$WAIT"
log "Capturing EVPN T1-EAD T2-MAC/IP T3-IMET T4-ES on leaf-1/2/3 and spine-1/2/3/4"
restore_uplinks
sleep 8
phase BASELINE

log ""
log "########## ISOLATE leaf-1 e1-1..e1-4 (e1-5 UP) ##########"
for i in 1 2 3 4; do
  docker exec leaf-1-site-1 ip link set e1-$i down
  log "  down e1-$i"
done
sleep "$WAIT"
phase ISOLATED

restore_uplinks
trap - EXIT
sleep 10
log "uplinks restored $(date -Iseconds)"
log "DONE $OUT"
echo DONE
