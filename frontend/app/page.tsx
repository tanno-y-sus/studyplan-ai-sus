"use client";

// S02 ダッシュボード

import Link from "next/link";
import { useEffect, useState } from "react";

import { AppShell, useUser } from "@/components/AppShell";
import { PlanCard } from "@/components/PlanCard";
import { TaskRow } from "@/components/TaskRow";
import { Alert, Bar, Button, Card, Kpi } from "@/components/ui";
import { api, fmtDate, type Plan, type PlanSummary } from "@/lib/api";
import { tr } from "@/lib/i18n";

export default function DashboardPage() {
  return (
    <AppShell
      crumb={<b className="text-slate-900">{tr("ダッシュボード")}</b>}
      actions={
        <Link href="/plans/new">
          <Button>{tr("＋ 新しいプランを作る")}</Button>
        </Link>
      }
    >
      <Dashboard />
    </AppShell>
  );
}

function Dashboard() {
  const user = useUser();
  const [plans, setPlans] = useState<PlanSummary[] | null>(null);
  const [current, setCurrent] = useState<Plan | null>(null);

  const load = () =>
    api<PlanSummary[]>("/plans").then(async (list) => {
      setPlans(list);
      // 今日が期間内のプランを優先し、なければ確定済みで未完了のプランを表示する
      const open = list.filter((p) => p.status === "active" && p.progress.percent < 100);
      const active =
        open.find((p) => p.start_date <= p.progress.today && p.progress.today <= p.end_date) ?? open[0];
      setCurrent(active ? await api<Plan>(`/plans/${active.id}`) : null);
    });

  useEffect(() => {
    load();
  }, []);

  if (!plans) return null;
  const today = current?.progress.today ?? new Date().toISOString().slice(0, 10);
  const todays = current?.tasks.filter((t) => t.date === today) ?? [];
  const todayHours = todays.reduce((s, t) => s + t.planned_hours, 0);

  return (
    <>
      <div>
        <h1 className="text-2xl font-bold">{tr("こんにちは、{0}さん", user?.name.split(" ")[0] ?? "")}</h1>
        <p className="text-sm text-slate-600">
          {current ? tr("今日（{0}）は {1} 件・合計 {2} 時間のタスクがあります", fmtDate(today), todays.length, todayHours) : tr("学習中のプランはありません")}
        </p>
      </div>

      {current && current.progress.delay_hours > 0 && (
        <Alert tone="orange" title={tr("予定より {0} 時間遅れています", current.progress.delay_hours)}>
          <div className="flex items-center justify-between gap-3">
            <span>「{current.topic}{tr("」で未完了のタスクがあります。リスケすると AI が残りの期間に再配分します。")}</span>
            <Link href={`/plans/${current.id}?reschedule=1`}>
              <Button variant="secondary" className="h-8">{tr("AI のリスケ案を見る")}</Button>
            </Link>
          </div>
        </Alert>
      )}

      {current && (
        <div className="grid grid-cols-2 gap-3 lg:flex lg:gap-5">
          <Kpi label={tr("達成率（{0}）", current.topic)} value={`${current.progress.percent}%`} sub={<Bar percent={current.progress.percent} />} />
          <Kpi label={tr("学習の実績")} value={`${current.progress.actual_hours}h`} sub={<span className="text-xs text-slate-500">{tr("計画")} {current.progress.planned_hours}h</span>} />
          <Kpi label={tr("終了日")} value={fmtDate(current.end_date)} />
          <Kpi label={tr("残りの予備時間")} value={`${current.progress.buffer_left_hours}h`} />
        </div>
      )}

      <div className="flex flex-col gap-5 lg:flex-row">
        <Card className="flex min-w-0 flex-col gap-3 lg:flex-[1.4]">
          <div className="flex items-center justify-between">
            <h2 className="font-bold">{tr("今日のタスク")}</h2>
            {current && (
              <Link href={`/plans/${current.id}`} className="text-sm font-bold text-blue-600">
                {tr("プラン詳細へ")}
              </Link>
            )}
          </div>
          {todays.length === 0 && <p className="text-sm text-slate-500">{tr("今日のタスクはありません")}</p>}
          {todays.map((t) => (
            <TaskRow key={t.id} task={t} onChange={load} />
          ))}
        </Card>
        <Card className="flex min-w-0 flex-col gap-2 lg:flex-1">
          <h2 className="font-bold">{tr("マイプラン")}</h2>
          {plans.length === 0 && (
            <p className="text-sm text-slate-500">
              {tr("まだプランがありません。")}<Link href="/plans/new" className="font-bold text-blue-600">{tr("新しいプランを作る")}</Link>
            </p>
          )}
          {plans.map((p) => (
            <PlanCard key={p.id} plan={p} />
          ))}
        </Card>
      </div>
    </>
  );
}
