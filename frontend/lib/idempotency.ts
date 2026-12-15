// Idempotency-Key theo thao tác nghiệp vụ: giữ nguyên khi thử lại cùng thao tác (mất phản hồi, lỗi 5xx),
// chỉ bỏ khóa khi máy chủ đã trả kết quả xác định (< 500) để lần gửi sau là một thao tác mới.
const pending = new Map<string, string>();

export function idempotencyKey(operation: string): string {
  let key = pending.get(operation);
  if (!key) {
    key = crypto.randomUUID();
    pending.set(operation, key);
  }
  return key;
}

export function settleIdempotency(operation: string, status: number): void {
  if (status < 500) pending.delete(operation);
}

const uuid = /^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/;

// Proxy chỉ chuyển tiếp khóa UUID chuẩn chữ thường; giá trị khác trả undefined để proxy từ chối trước khi gọi backend.
export function forwardedKey(value: string | null): string | null | undefined {
  if (value === null) return null;
  const key = value.trim().replace(/^"(.*)"$/, "$1");
  return uuid.test(key) ? key : undefined;
}
