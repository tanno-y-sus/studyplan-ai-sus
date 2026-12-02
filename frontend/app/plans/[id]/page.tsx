"use client";

// S06 プラン詳細・進捗（02-6 進捗管理・AI のリスケ）

import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { AppShell } from "@/components/AppShell";
import { MaterialCard } from "@/components/MaterialCard";
import { Alert, Badge, Bar, Button, Card, Kpi, Spinner } from "@/components/ui";
import { api, fmtDate, TASK_LABEL, topicColor, type Plan, type ReschedulePreview, type Task, type TaskUpdateResult } from "@/lib/api";
import { tr } from "@/lib/i18n";

const TONE = { learn: "blue", review: "green", exercise: "purple", video: "purple", buffer: "gray" } as const;

export default function PlanDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [plan, setPlan] = useState<Plan | null>(null);
  const [preview, setPreview] = useState<ReschedulePreview | null>(null);
  const [reason, setReason] = useState<string | null>(null);
  const [loadingPreview, setLoadingPreview] = useState(false);

  const load = useCallback(() => api<Plan>(`/plans/${id}`).then(setPlan), [id]);

  const openReschedule = useCallback(
    async (why: string | null = null) => {
      setLoadingPreview(true);
      setReason(why);
      try {
        setPreview(await api<ReschedulePreview>(`/plans/${id}/reschedule/preview`, { method: "POST", body: "{}" }));
      } finally {
        setLoadingPreview(false);
      }
    },
    [id],
  );

  // 実績が予定より少なかったとき：残りのタスクを入れたリスケ案を自動で作り、確認してもらう
  const onTaskUpdated = useCallback(
    async (result: TaskUpdateResult) => {
      await load();
      if (result.remainder) {
        await openReschedule(
          tr("「{0}」の実績が予定より {1}h 少なかったため、残り {2}h を「{3}」として、AI が今後の予定に組み直す案を作りました。", result.task.title, result.shortfall_hours, result.shortfall_hours, result.remainder.title),
        );
      }
    },
    [load, openReschedule],
  );

  useEffect(() => {
    load();
    if (typeof window !== "undefined" && new URLSearchParams(window.location.search).get("reschedule")) openReschedule();
  }, [load, openReschedule]);

  const apply = async () => {
    if (!preview) return;
    const updated = await api<Plan>(`/plans/${id}/reschedule/apply`, { method: "POST", body: JSON.stringify(preview) });
    setPlan(updated);
    setPreview(null);
  };

  return (
    <AppShell
      crumb={<>{tr("マイプラン ／")} <b className="text-slate-900">{plan?.topic}</b></>}
      actions={
        <Button onClick={() => openReschedule()} disabled={loadingPreview}>
          {loadingPreview ? tr("AI が組み直しています…") : tr("リスケする")}
        </Button>
      }
    >
      {plan && <Detail plan={plan} onTaskUpdated={onTaskUpdated} />}
      {preview && <RescheduleModal preview={preview} reason={reason} onClose={() => setPreview(null)} onApply={apply} />}
    </AppShell>
  );
}

function Detail({ plan, onTaskUpdated }: { plan: Plan; onTaskUpdated: (r: TaskUpdateResult) => void }) {
  const p = plan.progress;
  const multi = plan.topics.length > 1;
  return (
    <>
      <div className="grid grid-cols-2 gap-3 lg:flex lg:gap-5">
        <Kpi label={tr("達成率")} value={`${p.percent}%`} sub={<Bar percent={p.percent} />} />
        <Kpi label={tr("実績 / 計画")} value={<>{p.actual_hours}h <span className="text-xs text-slate-500">/ {p.planned_hours}h</span></>} />
        <Kpi label={tr("遅れ（今日まで）")} value={`${p.delay_hours}h`} tone={p.delay_hours > 0 ? "text-orange-700" : ""} />
        <Kpi label={tr("残りの予備時間")} value={`${p.buffer_left_hours}h`} />
      </div>
      {(multi || plan.topics.some((t) => t.kind === "exam")) && (
        <Card className="flex flex-col gap-3">
          <h2 className="font-bold">{tr("単元ごとの進み具合")}</h2>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {plan.topics.map((t) => (
              <div key={t.name} className="flex flex-col gap-1.5">
                <div className="flex items-center justify-between gap-2 text-sm">
                  <span className="flex items-center gap-1.5 font-bold">
                    <span className={`h-2.5 w-2.5 rounded-full ${topicColor(plan, t.name)}`} />
                    {t.name}
                  </span>
                  <span className="text-xs text-slate-500">
                    {t.percent}{tr("%（")}{t.done_hours}h / {t.planned_hours}{tr("h）")}
                  </span>
                </div>
                <Bar percent={t.percent} />
                {t.kind === "exam" && (
                  <div className="mt-1 flex flex-col gap-1 rounded-lg bg-slate-50 p-2">
                    <span className="text-[11px] text-slate-500">
                      {tr("試験日")} {t.exam_date ? fmtDate(t.exam_date) : "―"} {tr("・ 分野ごと")}
                    </span>
                    {t.areas.map((a) => {
                      const pct = a.planned_hours ? Math.round((a.done_hours / a.planned_hours) * 100) : 0;
                      return (
                        <div key={a.name} className="flex items-center gap-2 text-[11px]">
                          <span className="min-w-0 flex-1 truncate" title={a.name}>{a.name}</span>
                          <span className="w-16 shrink-0"><Bar percent={pct} color={pct >= 100 ? "bg-green-700" : "bg-blue-600"} /></span>
                          <span className="w-8 shrink-0 text-right text-slate-500">{pct}%</span>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            ))}
          </div>
        </Card>
      )}
      <div className="flex flex-col gap-5 xl:flex-row">
        <Card className="flex min-w-0 flex-col gap-3 xl:flex-[1.3]">
          <h2 className="font-bold">{tr("タスク一覧")}</h2>
          <p className="text-xs text-slate-500">
            {tr("チェック＝予定どおり終わった。実績を入れると、その時間で完了になります（予定より少ないときは、残りを組み直す案を出します）")}
          </p>
          <TaskTable plan={plan} today={p.today} onUpdated={onTaskUpdated} />
        </Card>
        <div className="flex min-w-0 flex-col gap-5 xl:flex-1">
          <Card className="flex flex-col gap-2.5">
            <h2 className="font-bold">{tr("教材")}</h2>
            {plan.materials.map((m) => <MaterialCard key={m.id} m={m} />)}
          </Card>
        </div>
      </div>
    </>
  );
}

function TaskTable({ plan, today, onUpdated }: { plan: Plan; today: string; onUpdated: (r: TaskUpdateResult) => void }) {
  const [error, setError] = useState<string | null>(null);
  const multi = plan.topics.length > 1;
  const update = async (t: Task, body: object) => {
    setError(null);
    try {
      onUpdated(await api<TaskUpdateResult>(`/tasks/${t.id}`, { method: "PATCH", body: JSON.stringify(body) }));
    } catch (e) {
      setError(e instanceof Error ? e.message : tr("保存できませんでした"));
    }
  };
  const commitActual = (t: Task, raw: string) => {
    const value = raw === "" ? 0 : Number(raw);
    if (Number.isNaN(value) || value === (t.actual_hours ?? 0)) return;
    update(t, { actual_hours: value });
  };
  return (
    <div className="flex flex-col gap-2">
      {error && <Alert tone="red">{error}</Alert>}
      <div className="max-h-[640px] overflow-auto">
        <table className="w-full min-w-[640px] text-sm">
          <thead className="sticky top-0 z-[1] bg-slate-50 text-left text-xs text-slate-500">
            <tr>
              <th className="px-3 py-2.5" />
              <th className="px-3 py-2.5">{tr("日付")}</th>
              <th className="px-3 py-2.5">{tr("タスク")}</th>
              <th className="px-3 py-2.5">{tr("種類")}</th>
              <th className="px-3 py-2.5">{tr("計画")}</th>
              <th className="px-3 py-2.5">{tr("実績")}</th>
              <th className="px-3 py-2.5">{tr("メモ")}</th>
            </tr>
          </thead>
          <tbody>
            {plan.tasks.map((t) => {
              const done = t.status === "done";
              const late = t.status === "todo" && t.date < today && t.type !== "buffer";
              return (
                <tr key={t.id} className={`border-b border-slate-100 ${late ? "bg-orange-50" : ""}`}>
                  <td className="px-3 py-2.5">
                    <button
                      aria-label={done ? tr("未完了に戻す") : tr("予定どおり完了")}
                      title={done ? tr("未完了に戻す（実績も消えます）") : tr("予定どおり完了（実績＝計画）")}
                      disabled={t.type === "buffer"}
                      onClick={() => update(t, { status: done ? "todo" : "done" })}
                      className={`inline-block h-[18px] w-[18px] rounded-[5px] border-2 ${done ? "border-blue-600 bg-blue-600" : "border-slate-400 bg-white"} disabled:opacity-30`}
                    />
                  </td>
                  <td className="whitespace-nowrap px-3 py-2.5">{fmtDate(t.date)}</td>
                  <td className={`px-3 py-2.5 ${done ? "text-slate-400 line-through" : ""}`}>
                    <span className="flex items-center gap-1.5">
                      {multi && t.topic && <span className={`h-2 w-2 shrink-0 rounded-full ${topicColor(plan, t.topic)}`} title={t.topic} />}
                      <span>
                        {t.title}
                        {t.area && t.area !== t.title && <span className="block text-[11px] text-slate-500">{tr("分野：")}{t.area}</span>}
                      </span>
                    </span>
                  </td>
                  <td className="px-3 py-2.5"><Badge tone={TONE[t.type]}>{tr(TASK_LABEL[t.type])}</Badge></td>
                  <td className="px-3 py-2.5">{t.planned_hours}h</td>
                  <td className="px-3 py-2.5">
                    {t.type !== "buffer" && (
                      <input
                        // 保存後の値で入力欄を作り直す（表示と保存した値がずれないように）
                        key={`${t.id}-${t.actual_hours ?? ""}`}
                        type="number"
                        step={0.25}
                        min={0}
                        aria-label={tr("{0} の実績（時間）", t.title)}
                        defaultValue={t.actual_hours ?? ""}
                        onBlur={(e) => commitActual(t, e.target.value)}
                        onKeyDown={(e) => e.key === "Enter" && (e.target as HTMLInputElement).blur()}
                        className="h-8 w-16 rounded border border-slate-300 px-1.5"
                      />
                    )}
                  </td>
                  <td className="px-3 py-2.5">
                    {late ? <Badge tone="orange">{tr("未完了")}</Badge> : (
                      t.type !== "buffer" && (
                        <input
                          defaultValue={t.memo ?? ""}
                          onBlur={(e) => e.target.value !== (t.memo ?? "") && update(t, { memo: e.target.value })}
                          placeholder={tr("メモ")}
                          className="h-8 w-28 rounded border border-slate-200 px-1.5 text-xs"
                        />
                      )
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function RescheduleModal({
  preview,
  reason,
  onClose,
  onApply,
}: {
  preview: ReschedulePreview;
  reason: string | null;
  onClose: () => void;
  onApply: () => void;
}) {
  const [busy, setBusy] = useState(false);
  return (
    <div className="fixed inset-0 z-20 flex items-center justify-center bg-slate-900/45 p-4">
      <div className="flex max-h-[90vh] w-full max-w-[620px] flex-col gap-4 overflow-auto rounded-2xl bg-white p-6 shadow-2xl">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-bold">{tr("AI のリスケ案")}</h2>
          <button onClick={onClose} className="text-slate-400" aria-label={tr("閉じる")}>✕</button>
        </div>
        {reason && (
          <Alert tone="blue" title={tr("実績が予定より少なかったため")}>
            {reason}{tr("「キャンセル」した場合、残りのタスクは元の日付に未完了のまま残ります（あとから「リスケする」で組み直せます）。")}
          </Alert>
        )}
        <p className="text-sm text-slate-600">
          {tr("未完了のタスク {0}h を、AI が {1} 以降の学習できる日（{2}日）に再配分しました。", preview.pending_hours, fmtDate(preview.today), preview.remaining_days)}
        </p>
        {preview.check_passed ? (
          <Alert tone="green" title={tr("✓ チェック済み")}>{tr("日付・1日の時間・合計時間を確認しました")}</Alert>
        ) : (
          <Alert tone="orange" title={tr("確認で問題が見つかりました")}>{preview.check_issues.join(" / ")}</Alert>
        )}
        {preview.changes.length === 0 ? (
          <p className="text-sm text-slate-500">{tr("日付が変わるタスクはありません")}</p>
        ) : (
          <div className="max-h-64 overflow-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 text-left text-xs text-slate-500">
                <tr><th className="px-3 py-2">{tr("変更内容")}</th><th className="px-3 py-2">{tr("移動先")}</th></tr>
              </thead>
              <tbody>
                {preview.changes.slice(0, 30).map((c, i) => (
                  <tr key={i} className="border-b border-slate-100">
                    <td className="px-3 py-2">{tr("{0}（{1}h）", c.title, c.hours)}{c.from_date && <span className="text-xs text-slate-500"> {tr("{0} から", fmtDate(c.from_date, false))}</span>}</td>
                    <td className="whitespace-nowrap px-3 py-2">{tr("{0} に移動", fmtDate(c.to_date))}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {preview.dropped.length > 0 && (
          <Alert tone="orange" title={tr("収まらないタスク")}>
            {preview.dropped.map((d) => tr("{0}（{1}）", d.title, d.reason)).join("、")}
          </Alert>
        )}
        <Alert tone="purple" title={tr("AI の判断")}>{preview.advice}</Alert>
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>{tr("キャンセル")}</Button>
          {busy ? <Spinner label={tr("適用しています…")} /> : (
            <Button disabled={!preview.check_passed} onClick={() => { setBusy(true); onApply(); }}>{tr("この内容でリスケ")}</Button>
          )}
        </div>
      </div>
    </div>
  );
}
