#!/bin/bash
# Option 4: why local T4 is missing. SRL originate vs SROS RIB.
set +e
OUT=/tmp/eda-opt4-t4-why.log
log() { echo "$@" | tee -a "$OUT"; }
srl() { docker exec "$1" sr_cli -e "$2" 2>/dev/null; }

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

: > "$OUT"
log "Option 4 T4 why $(date -Iseconds)"

for n in leaf-1-site-1 leaf-2-site-1; do
  log "======== $n ========"
  log "-- ethernet-segments state --"
  srl "$n" "info from state system ethernet-segments" | tee -a "$OUT" | head -80
  log "-- bgp evpn ethernet-segments --"
  srl "$n" "info from state network-instance default protocols bgp evpn bgp-instance 1 ethernet-segments" | head -60 | tee -a "$OUT"
  log "-- advertised T4 to first neighbor (if any) --"
  srl "$n" "show network-instance default protocols bgp routes evpn route-type 4" | head -40 | tee -a "$OUT"
  log "-- T4 summary --"
  srl "$n" "show network-instance default protocols bgp routes evpn route-type 4 summary" | tee -a "$OUT"
done

log "======== SROS spine-1 eth-seg / auto-disc ========"
sros_ssh 172.55.10.201 "show router bgp routes evpn eth-seg" | tee /tmp/opt4-sp1-eth-seg.txt | tee -a "$OUT" | head -80
log "---- auto-disc (T1) first 40 matching ----"
sros_ssh 172.55.10.201 "show router bgp routes evpn auto-disc" | tee /tmp/opt4-sp1-auto-disc.txt | grep -E "11.0.0.|ESI|Flag |Routes" | head -40 | tee -a "$OUT"

log "======== SROS spine-3 eth-seg ========"
sros_ssh 172.55.10.203 "show router bgp routes evpn eth-seg" | tee /tmp/opt4-sp3-eth-seg.txt | tee -a "$OUT" | head -80

log "DONE log=$OUT"
