#!/usr/bin/env bash
# Dừng sáu deployment; thêm --volumes để xóa toàn bộ dữ liệu dev (lần sau onboarding lại từ đầu).
set -euo pipefail
cd "$(dirname "$0")/.."
export HOST_BRIDGE_IP="${HOST_BRIDGE_IP:-$(docker network inspect bridge -f '{{(index .IPAM.Config 0).Gateway}}')}"
for code in a b c d e; do docker compose -f deploy/bank/compose.yaml --env-file "deploy/bank/bank-$code.env" down "$@"; done
docker compose -f deploy/napas/compose.yaml --profile auto-clearing --profile tools down "$@"
