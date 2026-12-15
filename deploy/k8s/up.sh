#!/usr/bin/env bash
# Dựng hệ thống NAPAS trên k3s một node của máy dev (nginx L7 + HPA + KEDA + PostgreSQL 1 primary + 2 standby)
# thay cho deployment Docker Compose của NAPAS. Hai ngân hàng vẫn là deployment Docker riêng (deploy/bank),
# gọi NAPAS qua cổng host 38000/38030. Cài k3s một lần theo docs/handbook/kubernetes-nginx.md (cần sudo).
# Tùy chọn: NAPAS_RESTORE_DUMP=<file.dump> khôi phục dữ liệu từ bản pg_dump trước bước onboarding ngân hàng.
set -euo pipefail
cd "$(dirname "$0")/../.."

export KUBECONFIG="${KUBECONFIG:-$HOME/.kube/k3s-napas.yaml}"
KEDA_VERSION="${KEDA_VERSION:-2.21.1}"
CNPG_VERSION="${CNPG_VERSION:-1.30.3}"
REGISTRY=localhost:15000
k() { kubectl "$@"; }
bank() { local env="deploy/bank/$1.env"; shift; docker compose -f deploy/bank/compose.yaml --env-file "$env" "$@"; }
admin() { k -n napas exec deploy/participants -- env NAPAS_ADMIN_PARTICIPANTS_URL=http://127.0.0.1:8001 python /app/ops/napas/admin.py "$@"; }

for tool in docker kubectl; do command -v "$tool" >/dev/null || { echo "Thiếu $tool" >&2; exit 1; }; done
k get nodes >/dev/null || { echo "Không kết nối được k3s qua $KUBECONFIG; xem hướng dẫn cài k3s." >&2; exit 1; }
HOST_BRIDGE_IP="${HOST_BRIDGE_IP:-$(docker network inspect bridge -f '{{(index .IPAM.Config 0).Gateway}}')}"
export HOST_BRIDGE_IP

# 1. Cổng 38000/38030 chuyển sang nginx trong cụm: dừng NAPAS Docker Compose (giữ volume, có thể quay lại bằng deploy/up.sh).
docker compose -f deploy/napas/compose.yaml --profile auto-clearing --profile tools down

# 2. Registry local cho k3s: Docker build rồi đẩy vào 127.0.0.1:15000; containerd của k3s kéo qua mirror trong registries.yaml.
#    k3s không dùng chung kho image với Docker nên không bao giờ dọn image Docker của dự án khác.
if ! docker container inspect napas-registry >/dev/null 2>&1; then
  docker run -d --name napas-registry --restart unless-stopped -p 127.0.0.1:15000:5000 -v napas-registry:/var/lib/registry registry:2
fi
docker start napas-registry >/dev/null

# 3. KEDA (autoscale worker theo backlog) và CloudNativePG (PostgreSQL HA); metrics-server cho HPA có sẵn trong k3s.
k apply --server-side -f "https://github.com/kedacore/keda/releases/download/v$KEDA_VERSION/keda-$KEDA_VERSION.yaml"
# Chạy lại: bản vá HA bên dưới đang quản lý spec.replicas của operator; --force-conflicts để manifest gốc ghi đè rồi vá lại ngay.
k apply --server-side --force-conflicts -f "https://github.com/cloudnative-pg/cloudnative-pg/releases/download/v$CNPG_VERSION/cnpg-$CNPG_VERSION.yaml"
k -n cnpg-system patch deployment cnpg-controller-manager --type=strategic --patch-file deploy/k8s/k3s/cnpg-operator-ha.yaml
k -n cnpg-system rollout status deployment/cnpg-controller-manager --timeout=300s

# 4. Build image từ mã nguồn hiện tại và đẩy vào registry local (tag dev, pod luôn kéo lại khi tạo).
docker build -f deploy/napas/Dockerfile -t napas-system:dev .
docker build -t napas-frontend:dev frontend
for image in napas-system napas-frontend; do
  docker tag "$image:dev" "$REGISTRY/$image:dev"
  docker push -q "$REGISTRY/$image:dev"
done

# 5. Danh bạ adapter ngân hàng theo IP bridge của host (pod k3s gọi cổng ngân hàng publish trên host).
k apply -f deploy/k8s/base/namespace.yaml
k -n napas create configmap napas-bank-directory --dry-run=client -o yaml \
  --from-literal=NAPAS_SWITCHING_BANK_ENDPOINTS="{\"BANK_A\": \"http://$HOST_BRIDGE_IP:38110\", \"BANK_B\": \"http://$HOST_BRIDGE_IP:38120\", \"BANK_C\": \"http://$HOST_BRIDGE_IP:38130\", \"BANK_D\": \"http://$HOST_BRIDGE_IP:38140\", \"BANK_E\": \"http://$HOST_BRIDGE_IP:38150\"}" | k apply -f -

# 6. Job migration là bất biến: xóa bản cũ rồi áp dụng overlay k3s; chờ cụm DB (primary + 2 standby), migration và từng Deployment.
k -n napas delete job migrate --ignore-not-found
k apply -k deploy/k8s/k3s
k -n napas wait --for=condition=Ready cluster/napas-db --timeout=600s
k -n napas wait --for=condition=complete job/migrate --timeout=300s
k -n keda wait --for=condition=available deployment --all --timeout=300s
k apply -k deploy/k8s/autoscaling-keda
if [ -n "${NAPAS_RESTORE_DUMP:-}" ]; then
  deploy/k8s/restore-db.sh "$NAPAS_RESTORE_DUMP"
fi
for name in participants gateway switching switching-worker settlement settlement-cutoff frontend nginx; do
  k -n napas rollout restart "deployment/$name" >/dev/null
  k -n napas rollout status "deployment/$name" --timeout=300s
done

for code in a b c d e; do
  upper="BANK_${code^^}"
  password="$(grep '^BANK_DEMO_MEMBER_PASSWORD=' "deploy/bank/bank-$code.env" | cut -d= -f2-)"
  status="$(admin show "$upper")"
  # 7. Ngân hàng đã ACTIVE (database cũ hoặc vừa khôi phục) thì giữ nguyên khóa; build lại image theo code hiện tại
  #    (seed chạy lại chỉ nâng cấp lược đồ kho demo, không ghi đè dữ liệu).
  if grep -q "'status': 'ACTIVE'" <<<"$status"; then
    bank "bank-$code" up -d --build --wait bank reconciler
    continue
  fi
  # 8. Database mới: khóa cũ trong volume không còn khớp, phải nhận khóa mới. Chỉ xóa volume khóa giả của ngân hàng dev;
  #    sổ tài khoản (bank-postgres) giữ nguyên.
  if grep -q "chưa đăng ký" <<<"$status"; then
    bank "bank-$code" down
    docker volume rm "napas-bank-${code}_bank-keys" >/dev/null 2>&1 || true
  fi
  # 9. Onboarding như deploy/up.sh: NAPAS phê duyệt, ngân hàng nhận khóa qua cổng thành viên, NAPAS kích hoạt ACTIVE.
  admin register "$upper" --password "$password"
  bank "bank-$code" up -d --build --wait bank reconciler
  bank "bank-$code" run --rm onboard
  admin activate "$upper"
done

cat <<INFO

NAPAS (k3s): gateway http://localhost:38000 · cổng thành viên/vận hành http://localhost:38030 (qua nginx)
Theo dõi:  KUBECONFIG=$KUBECONFIG kubectl -n napas get pods,hpa,scaledobject,cluster
INFO
