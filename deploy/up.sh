#!/usr/bin/env bash
# Dựng môi trường dev: hệ thống NAPAS và năm ngân hàng thành viên, mỗi bên là một deployment Docker Compose riêng.
set -euo pipefail
cd "$(dirname "$0")/.."

# 1. IP bridge của Docker trên host: ngân hàng và NAPAS gọi nhau qua cổng publish tại IP này, không lộ ra mạng ngoài.
HOST_BRIDGE_IP="${HOST_BRIDGE_IP:-$(docker network inspect bridge -f '{{(index .IPAM.Config 0).Gateway}}')}"
export HOST_BRIDGE_IP
# Chốt bù trừ tự động là opt-in: NAPAS_AUTO_CLEARING=1 bật profile auto-clearing (khoảng phiên NAPAS_AUTO_CUTOFF_INTERVAL giây).
profiles=()
[[ "${NAPAS_AUTO_CLEARING:-0}" == "1" ]] && profiles=(--profile auto-clearing)
# Quyết toán tự động cũng opt-in: NAPAS_AUTO_SETTLEMENT=1 bật profile auto-settlement (chu kỳ NAPAS_AUTO_SETTLE_INTERVAL giây).
[[ "${NAPAS_AUTO_SETTLEMENT:-0}" == "1" ]] && profiles+=(--profile auto-settlement)
napas() { docker compose -f deploy/napas/compose.yaml "${profiles[@]}" "$@"; }
bank() { local env="deploy/bank/$1.env"; shift; docker compose -f deploy/bank/compose.yaml --env-file "$env" "$@"; }

# 2. Hệ thống NAPAS chạy độc lập, không phụ thuộc ngân hàng nào đang sống.
napas up -d --build --wait

for code in a b c d e; do
  upper="BANK_${code^^}"
  password="$(grep '^BANK_DEMO_MEMBER_PASSWORD=' "deploy/bank/bank-$code.env" | cut -d= -f2-)"
  # 3. NAPAS phê duyệt thành viên và cấp mật khẩu cổng thành viên (bàn giao ngoài hệ thống cho ngân hàng).
  napas run --rm admin register "$upper" --password "$password"
  # 4. Ngân hàng dựng hệ thống riêng, tự nhận khóa qua cổng thành viên và chứng minh sở hữu khóa.
  bank "bank-$code" up -d --build --wait bank reconciler
  bank "bank-$code" run --rm onboard
  # 5. NAPAS kích hoạt ACTIVE sau khi có bằng chứng sở hữu khóa.
  napas run --rm admin activate "$upper"
done

cat <<INFO

NAPAS:   gateway http://localhost:38000 · cổng thành viên http://localhost:38030 · vận hành http://localhost:38030/operator
BANK_A:  http://localhost:38110
BANK_B:  http://localhost:38120
BANK_C:  http://localhost:38130
BANK_D:  http://localhost:38140
BANK_E:  http://localhost:38150
Tài khoản demo: 0967231469, 0867226364, 0392035115 và ops / mật khẩu 1
INFO
