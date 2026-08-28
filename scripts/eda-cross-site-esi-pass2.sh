#!/bin/bash
# Second-pass CP dump after stretched ES apply (no apply).
set +e
OUT=/tmp/eda-cross-site-esi-pass2.log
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
log "pass2 $(date -Iseconds) wait 90s for reloadDelay"
sleep 90
log "---- LAG CRs ----"
kubectl get interface -n clab-3-site-bl-spine lag-client-1-site-1 lag-client-3-site-2 -o wide | tee -a "$OUT"
kubectl get interface -n clab-3-site-bl-spine lag-client-1-site-1 -o jsonpath='{range .status.members[*]}{.node} {.nodeInterface} {.operationalState}{"\n"}{end}' | tee -a "$OUT"

for n in leaf-1-site-1 leaf-2-site-1 leaf-3-site-2 leaf-4-site-2; do
  log "==== $n ES + T4 + T1 ===="
  srl "$n" "info from state system ethernet-segments" > /tmp/xs-p2-$n-es.txt 2>&1
  srl "$n" "show network-instance default protocols bgp evpn ethernet-segments" >> /tmp/xs-p2-$n-es.txt 2>&1
  srl "$n" "info from state network-instance default protocols bgp evpn" | head -5 >> /tmp/xs-p2-$n-es.txt 2>&1
  log "-- ES file /tmp/xs-p2-$n-es.txt --"
  grep -E "esi|ESI|ethernet-segment|df|oper|lag|system-id" /tmp/xs-p2-$n-es.txt | head -60 | tee -a "$OUT"
  log "-- T4 full --"
  srl "$n" "show network-instance default protocols bgp routes evpn route-type 4 summary" | tee /tmp/xs-p2-$n-t4.txt | tee -a "$OUT"
  log "-- T1 ESI-02/03 excerpt --"
  srl "$n" "show network-instance default protocols bgp routes evpn route-type 1 summary" | tee /tmp/xs-p2-$n-t1.txt | grep -E "fe:2f:aa:00:00:0|11.0.0.|Status|Route-dist|ESI" | head -40 | tee -a "$OUT"
done

for pair in "spine-1-site-1 172.55.10.201" "spine-3-site-2 172.55.10.203"; do
  set -- $pair
  log "==== SROS $1 T4 ===="
  sros_ssh "$2" "show router bgp routes evpn eth-seg" | tee /tmp/xs-p2-$1-eth-seg.txt | grep -E "11.0.0.|ESI|Flag |Routes" | tee -a "$OUT"
done
log "DONE $(date -Iseconds)"
