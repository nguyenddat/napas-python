# 7. PHỤ LỤC

## 7.1. Lệnh quan sát và tạo sự cố trên cụm thực nghiệm

Các lệnh dưới đây dùng trên cụm k3s của trung tâm để quan sát số bản sao và tạo sự cố trong KB-03. Tên pod lấy từ kết quả của lệnh liệt kê pod.

```text
# Quan sát tự co giãn trong khi phát tải
kubectl -n napas get hpa -w
kubectl -n napas get deployments,pods

# Cưỡng bức dừng một pod API chuyển mạch khi còn tải
kubectl -n napas delete pod <pod> --force --grace-period=0
```

Các lệnh dưới đây được dùng trong S2 để xác định bản chính PostgreSQL, cưỡng bức tắt bản chính khi đang tải và xem bản nào được nâng lên làm bản chính.

```text
# Xác định bản chính hiện tại và vai trò của từng bản
kubectl -n napas get cluster napas-db
kubectl -n napas get pods -l cnpg.io/cluster=napas-db -L cnpg.io/instanceRole

# Cưỡng bức tắt pod đang là bản chính (S2 dùng napas-db-1)
kubectl -n napas delete pod napas-db-1 --force --grace-period=0

# Xem bản chính mới và trạng thái nhân bản đồng bộ trên bản chính mới (S2: napas-db-2)
kubectl -n napas get pods -l cnpg.io/cluster=napas-db -L cnpg.io/instanceRole
kubectl -n napas exec napas-db-2 -c postgres -- psql -Atc \
  "select application_name, state, sync_state from pg_stat_replication order by 1"
```

## 7.2. Phân công công việc

*Bảng 7.1. Phân công công việc trong nhóm*

| STT | Họ và tên | Mã sinh viên | Vai trò |
| --- | --- | --- | --- |
| 1 | Nguyễn Đình Đạt | B23DCCC032 | Cổng tiếp nhận (gateway): xác thực ngân hàng gửi, tiếp nhận lệnh có chữ ký, chống trùng và bàn giao; dịch vụ chuyển mạch (switching): định tuyến, gửi yêu cầu ghi có, xử lý chưa rõ kết quả và kiểm soát hạn mức, tần suất |
| 2 | Nguyễn Minh Quang | B23DCCC140 | Thiết kế ngân hàng thành viên mô phỏng (sổ tài khoản, giữ tiền, đối soát, giao diện khách hàng) và dịch vụ quản lý thành viên (participants): đăng ký, phê duyệt, khóa công khai và trạng thái thành viên |
| 3 | Nguyễn Chí Minh Hiếu | B23DCCC064 | Dịch vụ bù trừ và quyết toán (settlement): chốt kỳ bù trừ, tính vị thế ròng, báo cáo bù trừ và quyết toán theo thứ tự trên sổ mô phỏng NHNN |
