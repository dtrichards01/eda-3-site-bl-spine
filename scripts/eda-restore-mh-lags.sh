#!/bin/bash
# Restore ESI LAGs to in-site pairs (undo stretched leaf-1+leaf-3 experiment).
# Apply lag-client-1 first (frees leaf-3), then lag-client-3.
set -euo pipefail
NS=clab-3-site-bl-spine
YAML=${YAML:-/tmp/edge-mh-lags.yaml}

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
# lag-1, lag-3, lag-5
if len(docs) < 2:
    raise SystemExit("expected lag-1 and lag-3 docs")
Path("/tmp/lag-restore-1.yaml").write_text(docs[0])
Path("/tmp/lag-restore-3.yaml").write_text(docs[1])
if len(docs) >= 3:
    Path("/tmp/lag-restore-5.yaml").write_text(docs[2])
print("split ok")
PY

echo "==== restore lag-client-1 (leaf-1 + leaf-2) ===="
kubectl apply -f /tmp/lag-restore-1.yaml
sleep 8
kubectl delete interface -n "$NS" leaf-3-site-2-ethernet-1-5 --ignore-not-found=true
kubectl delete interface -n "$NS" leaf-2-site-1-ethernet-1-6 --ignore-not-found=true

echo "==== restore lag-client-3 (leaf-3 + leaf-4) ===="
kubectl apply -f /tmp/lag-restore-3.yaml
sleep 8
kubectl delete interface -n "$NS" leaf-3-site-2-ethernet-1-5 --ignore-not-found=true
kubectl delete interface -n "$NS" leaf-4-site-2-ethernet-1-6 --ignore-not-found=true

if [ -f /tmp/lag-restore-5.yaml ]; then
  kubectl apply -f /tmp/lag-restore-5.yaml
fi

sleep 15
kubectl get interface -n "$NS" lag-client-1-site-1 lag-client-3-site-2 lag-client-5-site-3 -o wide
kubectl get interface -n "$NS" lag-client-1-site-1 -o jsonpath='{range .status.members[*]}{.node} {.nodeInterface} {.operationalState}{"\n"}{end}'
echo '---- lag-3 members ----'
kubectl get interface -n "$NS" lag-client-3-site-2 -o jsonpath='{range .status.members[*]}{.node} {.nodeInterface} {.operationalState}{"\n"}{end}'
echo DONE_LAGS
