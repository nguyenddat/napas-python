#!/usr/bin/env bash
# Gỡ hệ thống NAPAS khỏi k3s: xóa namespace napas, gồm cả 3 instance PostgreSQL và volume dữ liệu của cụm.
# Giữ k3s, KEDA, CloudNativePG và registry local; ngân hàng Docker và volume NAPAS Docker Compose không bị đụng tới.
# Gỡ hẳn k3s: sudo /usr/local/bin/k3s-uninstall.sh
set -euo pipefail
export KUBECONFIG="${KUBECONFIG:-$HOME/.kube/k3s-napas.yaml}"
kubectl delete namespace napas --ignore-not-found --wait=true
