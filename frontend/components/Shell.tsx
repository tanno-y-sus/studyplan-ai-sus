import Link from "next/link";
import type { ReactNode } from "react";

export default function Shell({
  active,
  crumb,
  right,
  children,
}: {
  active: "dashboard" | "new" | "plans";
  crumb?: string;
  right?: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="logo">
          <span className="logo-mark">SP</span> StudyPlan AI
        </div>
        <nav>
          <Link href="/" className={active === "dashboard" ? "nav on" : "nav"}>
            ダッシュボード
          </Link>
          <Link href="/new" className={active === "new" ? "nav on" : "nav"}>
            新しいプランを作る
          </Link>
          <Link href="/plans" className={active === "plans" ? "nav on" : "nav"}>
            マイプラン
          </Link>
        </nav>
      </aside>
      <div className="main">
        <header className="topbar">
          <div className="crumb">
            {crumb ? (
              <>
                <span className="muted">新しいプランを作る ／ </span>
                <b>{crumb}</b>
              </>
            ) : (
              <b>{active === "dashboard" ? "ダッシュボード" : "マイプラン"}</b>
            )}
          </div>
          <div className="topbar-right">{right}</div>
        </header>
        <main className="content">{children}</main>
      </div>
    </div>
  );
}

export function Steps({ step }: { step: 1 | 2 | 3 }) {
  const items = ["条件入力", "スキル診断", "提案の確認"];
  return (
    <span className="steps">
      {items.map((t, i) => (
        <span key={t} className={step === i + 1 ? "step on" : "step"}>
          {i + 1}. {t}
          {i < 2 ? " — " : ""}
        </span>
      ))}
    </span>
  );
}
