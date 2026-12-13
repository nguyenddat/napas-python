import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "NAPAS · Cổng thành viên",
  description: "Hồ sơ thành viên và bàn giao khóa bảo mật NAPAS",
  robots: { index: false, follow: false },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="vi">
      <body>{children}</body>
    </html>
  );
}
