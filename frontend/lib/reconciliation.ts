type Snapshot = {
  balanced: boolean;
  issues: string[];
  checked_entries: number;
  checked_accounts: number;
  checked_attempts: number;
  mode: string;
};

const count = (value: unknown) => Number.isSafeInteger(value) && (value as number) >= 0;

export function reconciliationSummary(snapshot: Snapshot) {
  const { balanced, issues, checked_entries: entries, checked_accounts: accounts, checked_attempts: attempts } = snapshot;
  if (snapshot.mode !== "LOCAL_DEMO" || typeof balanced !== "boolean" ||
      !Array.isArray(issues) || !issues.every((issue) => typeof issue === "string") ||
      !count(entries) || !count(accounts) || !count(attempts)) {
    throw new Error("Dữ liệu đối soát không hợp lệ.");
  }
  const counts = `${entries} bút toán · ${accounts} tài khoản · ${attempts} lần thử quyết toán`;
  if (!balanced || issues.length) {
    return { error: `Sổ chưa cân bằng · ${counts}. ${issues.join(", ")}` };
  }
  return { notice: entries || accounts || attempts ? `Sổ cân bằng · ${counts}` : "Chưa có bút toán hoặc tài khoản để đối soát." };
}
