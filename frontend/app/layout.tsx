import "./globals.css";
import type { ReactNode } from "react";

export const metadata = { title: "StudyPlan AI", description: "AI が学習プランを提案" };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="ja">
      <body>{children}</body>
    </html>
  );
}
