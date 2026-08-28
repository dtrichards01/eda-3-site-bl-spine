#!/bin/bash
# L2 stretched vnet-l2 AllActive MH fail matrix. Ping 172.16.100.{1,3,5} only.
# Same injections as eda-fail-matrix-extra.sh. Restore on EXIT.
# F4-F6 skipped (SROS veth down does not take srsim ports down).
set +e
WAIT=20
WAIT_UP=20
PING_C=3
PING_W=2
RESTORE=()

restore_all() {
  echo '=== RESTORE ==='
  local i
  for (( i=${#RESTORE[@]}-1; i>=0; i-- )); do
    echo "  ${RESTORE[$i]}"
    eval "${RESTORE[$i]}" >/dev/null 2>&1
  done
  RESTORE=()
}
trap restore_all EXIT

down() {
  echo "  DOWN $1 $2"
  docker exec "$1" ip link set "$2" down
  RESTORE+=("docker exec $1 ip link set $2 up")
}

pingx() {
  local src="$1" dst="$2" label="$3"
  if docker exec "$src" ping -c "$PING_C" -W "$PING_W" "$dst" >/dev/null 2>&1; then
    printf '  %-22s OK\n' "$label" >&2
    echo OK
  else
    printf '  %-22s FAIL\n' "$label" >&2
    echo FAIL
  fi
}

run_matrix() {
  local id="$1"
  echo
  echo "======== $id : $2 ========"
  local a b c d e f
  a=$(pingx client-1-site-1 172.16.100.3 "c1->c3")
  b=$(pingx client-1-site-1 172.16.100.5 "c1->c5")
  c=$(pingx client-3-site-2 172.16.100.1 "c3->c1")
  d=$(pingx client-3-site-2 172.16.100.5 "c3->c5")
  e=$(pingx client-5-site-3 172.16.100.1 "c5->c1")
  f=$(pingx client-5-site-3 172.16.100.3 "c5->c3")
  echo "ROW $id | c1->c3=$a c1->c5=$b | c3->c1=$c c3->c5=$d | c5->c1=$e c5->c3=$f"
}

echo "=== L2 fail matrix start $(date -Iseconds) ==="
restore_all
RESTORE=()

run_matrix F0 "baseline L2 AllActive MH"

down leaf-1-site-1 e1-1
sleep "$WAIT"
run_matrix F1 "leaf-1 e1-1 down (1 of 4)"
restore_all
sleep "$WAIT_UP"

down leaf-1-site-1 e1-1
down leaf-1-site-1 e1-2
sleep "$WAIT"
run_matrix F2 "leaf-1 e1-1+e1-2 (2 of 4; not isolate)"
restore_all
sleep "$WAIT_UP"

down leaf-1-site-1 e1-1
down leaf-1-site-1 e1-2
down leaf-1-site-1 e1-3
down leaf-1-site-1 e1-4
sleep "$WAIT"
run_matrix F2iso "leaf-1 all 4 uplinks down, edge still UP"
restore_all
sleep "$WAIT_UP"

down leaf-1-site-1 e1-1
down leaf-1-site-1 e1-2
down leaf-1-site-1 e1-3
down leaf-1-site-1 e1-4
down leaf-1-site-1 e1-5
sleep "$WAIT"
run_matrix F2iso-edge "isolate leaf-1 AND shut e1-5"
restore_all
sleep "$WAIT_UP"

down leaf-1-site-1 e1-5
sleep "$WAIT"
run_matrix F9 "leaf-1 e1-5 down (c1 LAG member)"
restore_all
sleep "$WAIT_UP"

down leaf-3-site-2 e1-5
sleep "$WAIT"
run_matrix F10 "leaf-3 e1-5 down (c3 LAG member)"
restore_all
sleep "$WAIT_UP"

run_matrix F0-end "restored baseline"
echo DONE
