#!/bin/bash
# Restore in-site ESI LAGs, then Option 4 fabric with L2 vnet-l2 (no vnet-1).
set -euo pipefail
sed -i $'s/\r$//' /tmp/eda-restore-mh-lags.sh /tmp/eda-apply-option4.sh /tmp/eda-label-option4-wan.sh
chmod +x /tmp/eda-restore-mh-lags.sh /tmp/eda-apply-option4.sh /tmp/eda-label-option4-wan.sh
echo '########## RESTORE LAGS ##########'
bash /tmp/eda-restore-mh-lags.sh
echo '########## OPTION 4 + L2 ##########'
bash /tmp/eda-apply-option4.sh
echo ALL_DONE
