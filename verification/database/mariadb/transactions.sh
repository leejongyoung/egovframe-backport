#!/bin/bash
set -euo pipefail
if (( $# != 0 )); then
    echo '사용법: bash verification/database/mariadb/transactions.sh' >&2
    exit 2
fi
exec bash "$(dirname "$0")/run.sh" --transactions
