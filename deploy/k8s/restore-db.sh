#!/usr/bin/env bash
# Khôi phục một bản pg_dump (định dạng custom -Fc) vào primary hiện tại của cụm napas-db.
# Dùng khi chuyển dữ liệu giữa cụm (vd. kind → k3s); thay toàn bộ bảng hiện có bằng nội dung bản dump.
set -euo pipefail
cd "$(dirname "$0")/../.."

DUMP="${1:?Cách dùng: deploy/k8s/restore-db.sh <file.dump>}"
export KUBECONFIG="${KUBECONFIG:-$HOME/.kube/k3s-napas.yaml}"
k() { kubectl -n napas "$@"; }
WRITERS="participants gateway switching switching-worker settlement settlement-cutoff"

# 1. Dừng mọi tiến trình ghi DB; KEDA tạm dừng để không tự bật lại worker.
k annotate scaledobject switching-worker autoscaling.keda.sh/paused-replicas="0" --overwrite 2>/dev/null || true
for name in $WRITERS; do k scale "deployment/$name" --replicas=0 >/dev/null; done
# Worker quyết toán tự động là opt-in: dừng trong lúc khôi phục và để nguyên 0 bản, bật lại thủ công nếu cần.
k scale deployment/settlement-autosettle --replicas=0 >/dev/null 2>&1 || true
k wait --for=delete pod -l "app in (${WRITERS// /,})" --timeout=300s 2>/dev/null || true

# 2. Khôi phục vào primary: xóa đối tượng trùng tên rồi tạo lại; đối tượng thuộc tài khoản ứng dụng napas, không thuộc superuser.
primary="$(k get cluster napas-db -o jsonpath='{.status.currentPrimary}')"
k exec -i "$primary" -c postgres -- pg_restore -d napas --clean --if-exists --no-owner --role=napas --exit-on-error < "$DUMP"
k exec "$primary" -c postgres -- psql -d napas -Atc "SELECT 'alembic ' || version_num FROM alembic_version"

# 3. Bật lại; HPA nâng lên số bản tối thiểu, KEDA tiếp tục theo backlog.
for name in $WRITERS; do k scale "deployment/$name" --replicas=1 >/dev/null; done
k annotate scaledobject switching-worker autoscaling.keda.sh/paused-replicas- 2>/dev/null || true
for name in $WRITERS; do k rollout status "deployment/$name" --timeout=300s; done
