"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import {
  ArrowDownToLine,
  ArrowRight,
  Building2,
  Check,
  KeyRound,
  LockKeyhole,
  LogOut,
  ShieldCheck,
} from "lucide-react";
import { Badge } from "@/components/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Separator } from "@/components/ui/separator";

type Profile = {
  code: string;
  legal_name: string;
  registration_number: string;
  status: string;
  key_status: string;
  public_key: string | null;
};
const statuses: Record<string, string> = {
  ACTIVE: "Đang hoạt động",
  INACTIVE: "Chờ kích hoạt",
  SUSPENDED: "Tạm ngừng",
  TERMINATED: "Đã chấm dứt",
};
const keyStatuses: Record<string, string> = {
  AVAILABLE: "Sẵn sàng nhận",
  CLAIMED: "Đã bàn giao",
  UNAVAILABLE: "Chưa thể nhận khóa",
};

async function api(action: string, body?: object) {
  const response = await fetch(`/api/member/${action}`, {
    method: action === "me" ? "GET" : "POST",
    cache: "no-store",
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!response.ok) {
    const error = await response.json().catch(() => null);
    throw new Error(
      error?.detail?.message ?? "Không thể hoàn tất yêu cầu. Vui lòng thử lại.",
    );
  }
  return response;
}

export function MemberPortal() {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [confirmed, setConfirmed] = useState(false);

  useEffect(() => {
    api("me")
      .then((r) => r.json())
      .then(setProfile)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  async function login(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    const form = event.currentTarget;
    const values = new FormData(form);
    try {
      await api("login", {
        code: values.get("code"),
        password: values.get("password"),
      });
      form.reset();
      setProfile(await (await api("me")).json());
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function logout() {
    setBusy(true);
    setError("");
    try {
      await api("logout");
      setProfile(null);
      setConfirmed(false);
      setNotice("Bạn đã đăng xuất an toàn.");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function download() {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await api("private-key");
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "napas-private-key.pem";
      document.body.appendChild(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      setProfile((current) =>
        current ? { ...current, key_status: "CLAIMED" } : null,
      );
      setConfirmed(false);
      setNotice(
        "Đã gửi tệp khóa đến trình duyệt. Hãy kiểm tra thư mục tải xuống và lưu ở nơi an toàn.",
      );
    } catch (e) {
      setError((e as Error).message);
      try {
        setProfile(await (await api("me")).json());
      } catch {
        setProfile(null);
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="portal-shell">
      <a className="skip-link" href="#main">
        Đến nội dung chính
      </a>
      <header className="portal-topbar">
        <Link href="/" className="brand" aria-label="NAPAS, trang chủ">
          <span className="brand-mark">
            napas<span>↗</span>
          </span>
          <span className="brand-divider" />
          <span className="brand-caption">CỔNG THÀNH VIÊN</span>
        </Link>
        <div className="flex items-center gap-4">
          <span className="security-caption">
            <ShieldCheck aria-hidden="true" /> Không gian dành riêng cho thành
            viên
          </span>
          {profile && (
            <Button variant="outline" disabled={busy} onClick={logout}>
              <LogOut data-icon="inline-start" />
              Đăng xuất
            </Button>
          )}
        </div>
      </header>
      <main id="main" className="portal-main">
        <div className="eyebrow">
          THÀNH VIÊN / {profile ? "TỔNG QUAN" : "ĐĂNG NHẬP"}
        </div>
        {loading ? (
          <p role="status">Đang kiểm tra phiên đăng nhập…</p>
        ) : profile ? (
          <>
            <section className="page-heading">
              <div>
                <p className="overline">CHÀO MỪNG TRỞ LẠI</p>
                <h1>Không gian thành viên</h1>
                <p className="intro">
                  Quản lý hồ sơ và nhận khóa bảo mật của tổ chức bạn.
                </p>
              </div>
              <Badge tone="primary" dot>
                {profile.code}
              </Badge>
            </section>
            <div className="dashboard-grid">
              <Card>
                <CardHeader>
                  <div className="section-icon">
                    <Building2 aria-hidden="true" />
                  </div>
                  <CardTitle>Hồ sơ tổ chức</CardTitle>
                  <CardDescription>
                    Thông tin đã được NAPAS phê duyệt
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  <h2 className="organization-name">{profile.legal_name}</h2>
                  <dl className="profile-details">
                    <div>
                      <dt>Mã thành viên</dt>
                      <dd>{profile.code}</dd>
                    </div>
                    <div>
                      <dt>Số đăng ký</dt>
                      <dd>{profile.registration_number}</dd>
                    </div>
                    <div>
                      <dt>Phê duyệt hồ sơ</dt>
                      <dd>
                        <Badge tone="success" dot>
                          Đã phê duyệt
                        </Badge>
                      </dd>
                    </div>
                    <div>
                      <dt>Trạng thái thành viên</dt>
                      <dd>
                        <Badge
                          tone={
                            profile.status === "ACTIVE" ? "success" : "warning"
                          }
                          dot
                        >
                          {statuses[profile.status] ?? profile.status}
                        </Badge>
                      </dd>
                    </div>
                  </dl>
                </CardContent>
                <CardFooter>
                  <p className="text-sm text-muted-foreground">
                    Việc kích hoạt do quản trị viên NAPAS thực hiện.
                  </p>
                </CardFooter>
              </Card>
              <Card>
                <CardHeader>
                  <div className="flex items-center justify-between gap-3">
                    <div className="section-icon">
                      <KeyRound aria-hidden="true" />
                    </div>
                    <Badge
                      tone={
                        profile.key_status === "AVAILABLE"
                          ? "primary"
                          : "neutral"
                      }
                      dot
                    >
                      {keyStatuses[profile.key_status]}
                    </Badge>
                  </div>
                  <CardTitle>Khóa riêng của thành viên</CardTitle>
                  <CardDescription>
                    Ed25519 · Định dạng PEM / PKCS#8
                  </CardDescription>
                </CardHeader>
                <CardContent className="flex flex-col gap-5">
                  {profile.key_status === "AVAILABLE" ? (
                    <>
                      <p>
                        Khóa đã được tạo khi hồ sơ được phê duyệt. Chỉ tổ chức
                        của bạn được nhận tệp này.
                      </p>
                      <Alert>
                        <LockKeyhole />
                        <AlertTitle>Chỉ tải xuống một lần</AlertTitle>
                        <AlertDescription>
                          Khóa bị xóa khỏi máy chủ ngay khi yêu cầu nhận thành
                          công. Nếu mất kết nối hoặc không lưu được tệp, bạn
                          không thể tải lại. Hãy chuẩn bị nơi lưu trữ an toàn
                          trước khi tiếp tục.
                        </AlertDescription>
                      </Alert>
                      <FieldGroup>
                        <Field orientation="horizontal" data-disabled={busy}>
                          <input
                            id="confirm"
                            type="checkbox"
                            checked={confirmed}
                            disabled={busy}
                            onChange={(e) => setConfirmed(e.target.checked)}
                          />
                          <FieldLabel htmlFor="confirm">
                            Tôi hiểu khóa chỉ được nhận một lần và đã sẵn sàng
                            lưu tệp.
                          </FieldLabel>
                        </Field>
                      </FieldGroup>
                    </>
                  ) : (
                    <Alert>
                      <ShieldCheck />
                      <AlertTitle>
                        {profile.key_status === "CLAIMED"
                          ? "Khóa đã được bàn giao"
                          : "Không thể tải khóa hiện tại"}
                      </AlertTitle>
                      <AlertDescription>
                        {profile.key_status === "CLAIMED"
                          ? "Sử dụng bản khóa bạn đã lưu. Hệ thống không giữ bản sao để tải lại."
                          : "Hiện chưa thể cung cấp khóa cho thành viên này. Liên hệ quản trị viên để kiểm tra khả năng bàn giao. Nếu bản khóa đã bị loại bỏ trước đây, hệ thống không thể khôi phục."}
                      </AlertDescription>
                    </Alert>
                  )}
                </CardContent>
                <CardFooter>
                  <Button
                    className="w-full"
                    disabled={
                      busy || !confirmed || profile.key_status !== "AVAILABLE"
                    }
                    onClick={download}
                  >
                    <ArrowDownToLine data-icon="inline-start" />
                    {busy ? "Đang xử lý…" : "Nhận và tải khóa riêng"}
                  </Button>
                </CardFooter>
              </Card>
            </div>
            <section className="public-section">
              <Separator />
              <details>
                <summary>Xem khóa công khai của tổ chức</summary>
                <p className="text-sm text-muted-foreground">
                  Khóa công khai dùng để xác minh chữ ký; đây không phải khóa
                  riêng.
                </p>
                <pre>{profile.public_key ?? "Chưa có khóa công khai."}</pre>
              </details>
            </section>
          </>
        ) : (
          <div className="login-grid">
            <section className="login-story">
              <h1>Hồ sơ thành viên</h1>
              <p className="intro">Kiểm tra thông tin đăng ký, trạng thái kết nối và khóa của tổ chức.</p>
              <div className="trust-list">
                <div>
                  <ShieldCheck aria-hidden="true" />
                  <span>
                    <strong>Xác thực theo từng thành viên</strong>
                    <small>Chỉ truy cập thông tin thuộc tổ chức của bạn.</small>
                  </span>
                </div>
                <div>
                  <KeyRound aria-hidden="true" />
                  <span>
                    <strong>Bàn giao khóa một lần</strong>
                    <small>Chủ động nhận và bảo quản khóa riêng.</small>
                  </span>
                </div>
              </div>
            </section>
            <Card className="login-card">
              <CardHeader>
                <div className="section-icon">
                  <LockKeyhole aria-hidden="true" />
                </div>
                <CardTitle>
                  <h2>Đăng nhập thành viên</h2>
                </CardTitle>
                <CardDescription>
                  Sử dụng tài khoản do quản trị viên NAPAS cấp.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <form id="login-form" onSubmit={login}>
                  <FieldGroup>
                    <Field data-invalid={!!error} data-disabled={busy}>
                      <FieldLabel htmlFor="code">Mã thành viên</FieldLabel>
                      <Input
                        id="code"
                        name="code"
                        autoComplete="username"
                        placeholder="Mã tổ chức của bạn"
                        required
                        maxLength={64}
                        pattern="[A-Z0-9][A-Z0-9_-]*"
                        aria-invalid={!!error}
                        disabled={busy}
                      />
                    </Field>
                    <Field data-invalid={!!error} data-disabled={busy}>
                      <FieldLabel htmlFor="password">Mật khẩu</FieldLabel>
                      <Input
                        id="password"
                        name="password"
                        type="password"
                        autoComplete="current-password"
                        placeholder="Nhập mật khẩu"
                        required
                        maxLength={128}
                        aria-invalid={!!error}
                        disabled={busy}
                      />
                    </Field>
                    <Button type="submit" disabled={busy}>
                      {busy ? "Đang xác thực…" : "Đăng nhập"}
                      <ArrowRight data-icon="inline-end" />
                    </Button>
                  </FieldGroup>
                </form>
              </CardContent>
              <CardFooter>
                <p className="text-sm text-muted-foreground">
                  Chưa được cấp tài khoản hoặc cần hỗ trợ?
                  <br />
                  Liên hệ đầu mối quản trị NAPAS của tổ chức.
                </p>
              </CardFooter>
            </Card>
          </div>
        )}
        <div className="feedback" aria-live="polite">
          {error && (
            <Alert variant="destructive">
              <AlertTitle>Chưa thể hoàn tất</AlertTitle>
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          )}
          {notice && (
            <Alert>
              <Check />
              <AlertTitle>Thông báo</AlertTitle>
              <AlertDescription>{notice}</AlertDescription>
            </Alert>
          )}
        </div>
      </main>
      <footer className="portal-footer">
        <span>NAPAS / CỔNG THÀNH VIÊN</span>
        <span>
          <LockKeyhole aria-hidden="true" /> Bảo vệ thông tin · Kết nối tin cậy
        </span>
      </footer>
    </div>
  );
}
