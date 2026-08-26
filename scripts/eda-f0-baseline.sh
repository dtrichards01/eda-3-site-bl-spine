#!/bin/bash
# F0 ping matrix for clab-3-site-bl-spine. Run on k0r4.
ok() {
  if docker exec "$1" ping -c 2 -W 1 "$2" >/dev/null 2>&1; then
    echo "OK   $3"
  else
    echo "FAIL $3"
  fi
}
ok client-1-site-1 172.16.11.254 'c1 GW 11.254'
ok client-2-site-1 172.16.11.254 'c2 GW 11.254'
ok client-3-site-2 172.16.12.254 'c3 GW 12.254'
ok client-4-site-2 172.16.12.254 'c4 GW 12.254'
ok client-5-site-3 172.16.13.254 'c5 GW 13.254'
ok client-6-site-3 172.16.13.254 'c6 GW 13.254'
ok client-1-site-1 172.16.11.2 'c1->c2'
ok client-3-site-2 172.16.12.2 'c3->c4'
ok client-5-site-3 172.16.13.2 'c5->c6'
ok client-1-site-1 172.16.12.254 'c1->12.254'
ok client-1-site-1 172.16.13.254 'c1->13.254'
ok client-1-site-1 172.16.12.1 'c1->c3 (MH SA)'
ok client-1-site-1 172.16.13.1 'c1->c5 (MH AA)'
ok client-3-site-2 172.16.11.1 'c3->c1'
ok client-3-site-2 172.16.11.254 'c3->11.254'
ok client-5-site-3 172.16.11.1 'c5->c1'
ok client-5-site-3 172.16.12.1 'c5->c3'
ok client-2-site-1 172.16.12.1 'c2->c3'
ok client-4-site-2 172.16.13.2 'c4->c6'
