import { Badge } from "@/components/badge";
import { Button } from "@/components/ui/button";

const processing = {
  PROCESSING: "Đang xử lý lệnh",
  ACCEPTED: "Ngân hàng đã chấp nhận lệnh",
  REJECTED: "Lệnh bị từ chối",
  UNKNOWN: "Chưa xác định kết quả. Hãy tra cứu lại trước khi gửi lệnh khác.",
};

const settlement = {
  NOT_ELIGIBLE: "Chưa đủ điều kiện bù trừ",
  PENDING: "Chờ chốt phiên bù trừ",
  BATCHED: "Đã vào kỳ bù trừ, chờ quyết toán",
  SETTLED_LOCAL: "Đã quyết toán trong môi trường mô phỏng",
  UNAVAILABLE: "Chưa lấy được trạng thái từ service settlement. Hãy cập nhật lại.",
};

const rejectionReasons: Record<string, string> = {
  AML_AMOUNT_LIMIT: "Vượt hạn mức số tiền mỗi lệnh theo quy tắc kiểm soát mô phỏng. Ngân hàng nhận chưa được yêu cầu ghi có.",
  AML_VELOCITY_LIMIT: "Vượt số lệnh cho phép của tài khoản gửi trong cửa sổ thời gian. Ngân hàng nhận chưa được yêu cầu ghi có.",
};

export type Payment = {
  id: string;
  receipt_id: string;
  message_id: string;
  source_bank: string;
  destination_bank: string;
  amount: number;
  processing_state: keyof typeof processing;
  settlement_state: keyof typeof settlement;
  reason: string | null;
  batch_id: string | null;
};

type PaymentStatusProps = {
  payment: Payment;
  refreshing: boolean;
  onRefresh: () => void;
};

export function PaymentStatus({
  payment,
  refreshing,
  onRefresh,
}: PaymentStatusProps) {
  const error = ["UNKNOWN", "REJECTED"].includes(payment.processing_state);
  return (
    <div className="flex flex-col items-start gap-3">
      <dl className="grid w-full divide-y text-sm">
        <div className="grid gap-2 py-3">
          <dt className="text-muted-foreground">Xử lý tại ngân hàng</dt>
          <dd role="status">
            <Badge tone={error ? "danger" : payment.processing_state === "ACCEPTED" ? "success" : "warning"}>
              {payment.processing_state}
            </Badge>
            <p className="mt-2">{processing[payment.processing_state]}</p>
          </dd>
        </div>
        <div className="py-3">
          <dt className="text-muted-foreground">Bù trừ / quyết toán</dt>
          <dd role="status" className="font-medium">{settlement[payment.settlement_state]}</dd>
        </div>
        {[
          ["Mã lệnh", payment.id],
          ["Mã tiếp nhận", payment.receipt_id],
          ["Mã thông điệp", payment.message_id],
          ["Ngân hàng gửi → nhận", `${payment.source_bank} → ${payment.destination_bank}`],
          ["Số tiền", `${payment.amount.toLocaleString("vi-VN")} VND`],
          ["Lý do", payment.reason ? rejectionReasons[payment.reason] ?? payment.reason : null],
          ["Kỳ bù trừ", payment.batch_id],
        ].map(([label, value]) => value && (
          <div key={label} className="grid gap-1 py-3 sm:grid-cols-[9rem_1fr]">
            <dt className="text-muted-foreground">{label}</dt>
            <dd className="font-medium wrap-anywhere">{value}</dd>
          </div>
        ))}
      </dl>
      <Button
        type="button"
        variant="outline"
        disabled={refreshing}
        onClick={onRefresh}
      >
        {refreshing ? "Đang cập nhật…" : "Cập nhật trạng thái"}
      </Button>
    </div>
  );
}
