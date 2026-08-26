#!/bin/bash
# Extra-uplink + ESI LAG failure catalog. Same ping matrix as the
# 2026-08-26 BFD single-uplink run. Restore on EXIT.
# F2 same-injection = 2 of 4 uplinks (not isolate).
# F2iso = all 4 leaf-1 uplinks, edge still UP (host ECMP onto isolated leaf).
# F2iso-edge = also shut e1-5 until the leaf rejoins (required for AllActive).
# F9 = c1 LAG member. F10 = c3 active-backup primary.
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
  docker exec client-1-site-1 ip route replace 172.16.0.0/16 via 172.16.11.254 dev bond0 2>/dev/null
  docker exec client-3-site-2 ip route replace 172.16.0.0/16 via 172.16.12.254 dev bond0 2>/dev/null
  docker exec client-5-site-3 ip route replace 172.16.0.0/16 via 172.16.13.254 dev bond0 2>/dev/null
}
trap restore_all EXIT

down() {
  echo "  DOWN $1 $2"
  docker exec "$1" ip link set "$2" down
  RESTORE+=("docker exec $1 ip link set $2 up")
}

link_state() {
  echo "  LINK $1 $2: $(docker exec "$1" ip -o link show "$2" 2>/dev/null | grep -oE 'state [A-Z]+' | head -1)"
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

bgp_ebgp() {
  local box="$1"
  echo "  eBGP $box"
  docker exec "$box" sr_cli "show network-instance default protocols bgp neighbor" 2>&1 \
    | grep -E 'bgpgroup-|established|idle|active|Connect|ethernet-1' | grep -v ibgp | head -20
}

bfd_leaf() {
  echo "  BFD $1"
  docker exec "$1" sr_cli "info from state bfd" 2>&1 | grep -E 'subinterface|session-state' | head -24
}

bond_c1() {
  echo "  C1 bond"
  docker exec client-1-site-1 cat /proc/net/bonding/bond0 2>/dev/null \
    | grep -E 'Bonding Mode|MII Status|Slave Interface|aggregator id|Actor Churn'
}

bond_c3() {
  echo "  C3 bond"
  docker exec client-3-site-2 cat /proc/net/bonding/bond0 2>/dev/null \
    | grep -E 'Bonding Mode|Currently Active Slave|MII Status|Slave Interface'
}

run_matrix() {
  local id="$1"
  echo
  echo "======== $id : $2 ========"
  local a b c d e f g h i
  a=$(pingx client-1-site-1 172.16.11.254 "c1->11.254")
  b=$(pingx client-1-site-1 172.16.11.2   "c1->c2")
  c=$(pingx client-1-site-1 172.16.12.254 "c1->12.254")
  d=$(pingx client-1-site-1 172.16.12.1   "c1->c3")
  e=$(pingx client-1-site-1 172.16.13.254 "c1->13.254")
  f=$(pingx client-1-site-1 172.16.13.1   "c1->c5")
  g=$(pingx client-3-site-2 172.16.11.1   "c3->c1")
  h=$(pingx client-3-site-2 172.16.11.254 "c3->11.254")
  i=$(pingx client-5-site-3 172.16.11.1   "c5->c1")
  echo "ROW $id | $a $b | $c $d | $e $f | $g $h | $i"
}

echo '=== start extra-uplink catalog ==='
echo "time $(date -Iseconds)"
restore_all
RESTORE=()

run_matrix F0 "baseline extra-uplink + ESI LAG"
bgp_ebgp leaf-1-site-1
bfd_leaf leaf-1-site-1
bond_c1
bond_c3

# F1 — one of four leaf-1 uplinks (same injection as old F1)
down leaf-1-site-1 e1-1
sleep "$WAIT"
link_state leaf-1-site-1 e1-1
link_state leaf-1-site-1 e1-2
link_state leaf-1-site-1 e1-3
link_state leaf-1-site-1 e1-4
bgp_ebgp leaf-1-site-1
run_matrix F1 "leaf-1 e1-1 down (1 of 4)"
restore_all
sleep "$WAIT_UP"

# F2 — same injection as old isolate (e1-1+e1-2). Remaining: e1-3 to spine-1, e1-4 to spine-2.
down leaf-1-site-1 e1-1
down leaf-1-site-1 e1-2
sleep "$WAIT"
link_state leaf-1-site-1 e1-1
link_state leaf-1-site-1 e1-2
link_state leaf-1-site-1 e1-3
link_state leaf-1-site-1 e1-4
bgp_ebgp leaf-1-site-1
run_matrix F2 "leaf-1 e1-1+e1-2 (2 of 4; not isolate)"
restore_all
sleep "$WAIT_UP"

# F2iso — isolate leaf-1 with edge still UP. AllActive c1 still ECMP to leaf-1.
down leaf-1-site-1 e1-1
down leaf-1-site-1 e1-2
down leaf-1-site-1 e1-3
down leaf-1-site-1 e1-4
sleep "$WAIT"
link_state leaf-1-site-1 e1-1
link_state leaf-1-site-1 e1-2
link_state leaf-1-site-1 e1-3
link_state leaf-1-site-1 e1-4
bgp_ebgp leaf-1-site-1
bond_c1
run_matrix F2iso "leaf-1 all 4 uplinks down (isolate D5)"
restore_all
sleep "$WAIT_UP"

# F3 — one uplink on two sites
down leaf-1-site-1 e1-1
down leaf-3-site-2 e1-1
sleep "$WAIT"
link_state leaf-1-site-1 e1-1
link_state leaf-3-site-2 e1-1
run_matrix F3 "leaf-1 e1-1 + leaf-3 e1-1"
restore_all
sleep "$WAIT_UP"

# F4 — site-1 c3 both Linux ends; c4 remains
down spine-1-site-1 e1-1-c3-1
down spine-2-site-1 e1-1-c3-1
sleep "$WAIT"
link_state spine-1-site-1 e1-1-c3-1
link_state spine-2-site-1 e1-1-c3-1
link_state spine-1-site-1 e1-1-c4-1
run_matrix F4 "site-1 c3 both ends (c4 still up)"
restore_all
sleep "$WAIT_UP"

# F5 — c3 + WAN spine-1 c5 (same as old; SROS caveat)
down spine-1-site-1 e1-1-c3-1
down spine-1-site-1 e1-1-c5-1
sleep "$WAIT"
link_state spine-1-site-1 e1-1-c3-1
link_state spine-1-site-1 e1-1-c5-1
link_state spine-3-site-2 e1-1-c5-1
run_matrix F5 "c3 + WAN spine-1 c5"
restore_all
sleep "$WAIT_UP"

# F6 — WAN s1-s2 c5 + WAN s2-s3 spine-3 c7
down spine-1-site-1 e1-1-c5-1
down spine-3-site-2 e1-1-c7-1
sleep "$WAIT"
link_state spine-1-site-1 e1-1-c5-1
link_state spine-3-site-2 e1-1-c5-1
link_state spine-3-site-2 e1-1-c7-1
link_state spine-5-site-3 e1-1-c7-1
run_matrix F6 "WAN s1-s2 c5 + WAN s2-s3 spine-3 c7"
restore_all
sleep "$WAIT_UP"

# F7 — both site-1 D5s lose e1-1 (one of two links to spine-1)
down leaf-1-site-1 e1-1
down leaf-2-site-1 e1-1
sleep "$WAIT"
link_state leaf-1-site-1 e1-1
link_state leaf-2-site-1 e1-1
bgp_ebgp leaf-1-site-1
run_matrix F7 "both site-1 D5s e1-1 down"
restore_all
sleep "$WAIT_UP"

run_matrix F8 "post-test baseline"
bgp_ebgp leaf-1-site-1

# F9 — pull c1 LAG member on leaf-1 (access, not fabric)
down leaf-1-site-1 e1-5
sleep "$WAIT"
link_state leaf-1-site-1 e1-5
bond_c1
run_matrix F9 "leaf-1 e1-5 down (c1 LAG member)"
restore_all
sleep "$WAIT_UP"

# F10 — pull c3 primary slave (active-backup)
down client-3-site-2 eth1
sleep "$WAIT"
bond_c3
run_matrix F10 "client-3 eth1 down (SA primary)"
restore_all
sleep "$WAIT_UP"

run_matrix F11 "final restore after extras"
echo DONE
echo "time $(date -Iseconds)"
