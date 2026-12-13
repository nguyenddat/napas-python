type Snapshot = {
  balanced: boolean;
  issues: string[];
  checked_entries: number;
  checked_accounts: number;
  mode: string;
};

export function reconciliationSummary(snapshot: Snapshot) {
  const { balanced, issues, checked_entries: entries, checked_accounts: accounts } = snapshot;
  if (snapshot.mode !== "LOCAL_DEMO" || typeof balanced !== "boolean" ||
      !Array.isArray(issues) || !issues.every((issue) => typeof issue === "string") ||
      !Number.isSafeInteger(entries) || entries < 0 || !Number.isSafeInteger(accounts) || accounts < 0) {
    throw new Error("Dữ liệu đối soát không hợp lệ.");
  }
  const counts = `${entries} bút toán · ${accounts} tài khoản`;
  if (!balanced || issues.length) {
    return { error: `Sổ chưa cân bằng · ${counts}. ${issues.join(", ")}` };
  }
  return { notice: entries || accounts ? `Sổ cân bằng · ${counts}` : "Chưa có bút toán hoặc tài khoản để đối soát." };
}
