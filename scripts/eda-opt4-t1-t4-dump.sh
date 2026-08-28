#!/bin/bash
set +e
srl() { docker exec "$1" sr_cli -e "$2" 2>/dev/null; }
for n in leaf-1-site-1 leaf-2-site-1 leaf-3-site-2 leaf-4-site-2; do
  echo "======== $n T1 ========"
  srl "$n" "show network-instance default protocols bgp routes evpn route-type 1 summary"
  echo "======== $n T4 ========"
  srl "$n" "show network-instance default protocols bgp routes evpn route-type 4 summary"
done
