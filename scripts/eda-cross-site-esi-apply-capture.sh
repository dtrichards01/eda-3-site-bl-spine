#!/bin/bash
# Apply stretched ES experiment (leaf-1 + leaf-3) then dump Type-4 CP.
# Restore: kubectl apply -f /tmp/edge-mh-lags.yaml  (or EDA backup)
# Do not clab deploy / restart.
set +e
NS=clab-3-site-bl-spine
OUT=${OUT:-/tmp/eda-cross-site-esi.log}
YAML=${YAML:-/tmp/lag-cross-site-esi-experiment.yaml}

log() { echo "$@" | tee -a "$OUT"; }

srl() {
  docker exec "$1" sr_cli -e "$2" 2>/dev/null
}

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

dump_t4_srl() {
  local n=$1
  local f=/tmp/xs-esi-${n}-t4.txt
  srl "$n" "show network-instance default protocols bgp routes evpn route-type 4 summary" >"$f" 2>&1
  log "---- SRL $n T4 (file=$f) ----"
  grep -E "11\.0\.0\.|esi|ESI|used|Tag|Next-hop|Route-distinguisher|Flags" "$f" | head -80 | tee -a "$OUT"
}

dump_t4_sros() {
  local name=$1 ip=$2
  local f=/tmp/xs-esi-${name}-eth-seg.txt
  sros_ssh "$ip" "show router bgp routes evpn eth-seg" >"$f" 2>&1
  log "---- SROS $name ($ip) T4 eth-seg (file=$f) ----"
  grep -E "11\.0\.0\.|ESI|Flag |Routes :|No Matching|u\*>|i u" "$f" | head -80 | tee -a "$OUT"
}

: > "$OUT"
log "Cross-site ESI experiment $(date -Iseconds)"
log "YAML=$YAML"

python3 - <<PY
from pathlib import Path
text = Path("$YAML").read_text()
parts = []
buf = []
for line in text.splitlines(True):
    if line.strip() == "---" and buf:
        parts.append("".join(buf))
        buf = [line]
    else:
        buf.append(line)
if buf:
    parts.append("".join(buf))
docs = [p for p in parts if "kind:" in p]
if len(docs) < 2:
    raise SystemExit("expected 2 Interface docs, got %d" % len(docs))
Path("/tmp/lag-exp-3.yaml").write_text(docs[0])
Path("/tmp/lag-exp-1.yaml").write_text(docs[1])
print("split ok: lag-3 then lag-1")
PY

log "==== STEP 1: shrink lag-client-3 to leaf-4 only (free leaf-3 e1-5) ===="
kubectl apply -f /tmp/lag-exp-3.yaml
sleep 10
kubectl delete interface -n "$NS" leaf-3-site-2-ethernet-1-5 --ignore-not-found=true
log "interface list after lag-3 shrink:"
kubectl get interface -n "$NS" | grep -E "lag-client|leaf-3-site-2-ethernet-1-5|leaf-2-site-1-ethernet-1-6" | tee -a "$OUT"

log "==== STEP 2: stretch lag-client-1 to leaf-1 + leaf-3 ===="
kubectl apply -f /tmp/lag-exp-1.yaml
APPLY_RC=$?
log "lag-1 apply rc=$APPLY_RC"
sleep 8
kubectl delete interface -n "$NS" leaf-2-site-1-ethernet-1-6 --ignore-not-found=true

log "==== WAIT for LAG / node config ===="
sleep 25
kubectl get interface -n "$NS" lag-client-1-site-1 lag-client-3-site-2 -o wide | tee -a "$OUT"
log "---- lag-client-1 yaml (members + status) ----"
kubectl get interface -n "$NS" lag-client-1-site-1 -o yaml | tee -a "$OUT" | head -120
log "---- lag-client-3 yaml (members + status) ----"
kubectl get interface -n "$NS" lag-client-3-site-2 -o yaml | tee /tmp/xs-esi-lag3.yaml | head -80 | tee -a "$OUT"

log "==== On-box LAG / ESI (SRL) ===="
for n in leaf-1-site-1 leaf-2-site-1 leaf-3-site-2 leaf-4-site-2; do
  log "---- $n interface ethernet-1/5 ethernet-1/6 lag* ----"
  srl "$n" "show interface ethernet-1/5" | grep -E "ethernet-1/5|oper-state|lag|esi|ESI|mac" | head -40 | tee -a "$OUT"
  srl "$n" "show interface ethernet-1/6" | grep -E "ethernet-1/6|oper-state|lag|esi|ESI|mac" | head -20 | tee -a "$OUT"
  srl "$n" "info from state network-instance default protocols bgp evpn ethernet-segments" 2>/dev/null | head -80 | tee -a "$OUT"
done

log "==== T4 on D5s ===="
dump_t4_srl leaf-1-site-1
dump_t4_srl leaf-2-site-1
dump_t4_srl leaf-3-site-2
dump_t4_srl leaf-4-site-2

log "==== T4 on site-1/2 RRs (reflect, not DF) ===="
dump_t4_sros spine-1-site-1 172.55.10.201
dump_t4_sros spine-2-site-1 172.55.10.202
dump_t4_sros spine-3-site-2 172.55.10.203
dump_t4_sros spine-4-site-2 172.55.10.204

log "DONE $(date -Iseconds)  log=$OUT"
echo "LOG=$OUT"
