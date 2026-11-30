"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { api } from "@/lib/api";

type Task = { plan_id: number; plan_title: string; key: string; kind: "study" | "review" | "buffer"; title: string; hours: number; done: boolean };
type Progress = {
  id: number; title: string; status: "active" | "completed"; current_level: number; target_level: number;
  start_date: string; end_date: string; done_hours: number; total_hours: number; percent: number;
};
type Dash = { today: string; tasks: Task[]; progress: Progress[] };

const KIND = { study: "学習", review: "復習", buffer: "予備" } as const;

export default function Dashboard() {
  const [d, setD] = useState<Dash | null>(null);
  const load = () => api<Dash>("/dashboard").then(setD).catch(() => setD({ today: "", tasks: [], progress: [] }));
  useEffect(() => { load(); }, []);

  const toggle = async (t: Task) => {
    // 先に画面へ反映し、完了後(失敗時も)再取得して状態を揃える
    setD((cur) => cur && { ...cur, tasks: cur.tasks.map((x) => (x.key === t.key && x.plan_id === t.plan_id ? { ...x, done: !t.done } : x)) });
    try {
      await api(`/plans/${t.plan_id}/tasks`, { json: { key: t.key, done: !t.done } });
    } finally {
      load();
    }
  };

  const today = d?.today ? new Date(d.today + "T00:00:00") : new Date();
  const label = `${today.getMonth() + 1}/${today.getDate()}（${"日月火水木金土"[today.getDay()]}）`;
  const hours = d ? Math.round(d.tasks.reduce((s, t) => s + t.hours, 0) * 10) / 10 : 0;

  return (
    <Shell active="dashboard" right={<Link href="/new" className="btn primary">＋ 新しいプランを作る</Link>}>
      {d === null ? <div className="muted">読み込み中…</div> : (
        <>
          <h1 className="greet">ダッシュボード</h1>
          <div className="muted" style={{ marginBottom: 18 }}>
            今日は {d.tasks.length} 件・合計 {hours} 時間のタスクがあります
          </div>
          <div className="grid2 dash">
            <div className="card">
              <h2>今日のタスク（{label}）</h2>
              {d.tasks.length === 0 ? (
                <div className="muted">今日のタスクはありません。</div>
              ) : d.tasks.map((t) => (
                <label key={t.plan_id + t.key} className={t.done ? "task done" : "task"}>
                  <input type="checkbox" checked={t.done} onChange={() => toggle(t)} />
                  <span className="task-body">
                    <b>{t.title}</b>
                    <small>{t.plan_title}</small>
                  </span>
                  <span className={`kind ${t.kind}`}>{KIND[t.kind]}</span>
                  <span className="muted">{t.hours}h</span>
                </label>
              ))}
            </div>
            <div className="card">
              <h2>現在の進捗状況</h2>
              {d.progress.length === 0 ? (
                <div className="muted">学習中・完了のプランはありません。</div>
              ) : d.progress.map((p) => (
                <div key={p.id} className="prog-item">
                  <div className="prog-top">
                    <b>{p.title}</b>
                    <span className={`badge ${p.status === "completed" ? "green" : "catalog"}`}>
                      {p.status === "completed" ? "完了" : "学習中"}
                    </span>
                  </div>
                  <div className="muted prog-sub">
                    {p.start_date}〜{p.end_date} ・ {p.done_hours}h / {p.total_hours}h（{p.percent}%）
                  </div>
                  <div className="meter"><i className={p.status === "completed" ? "green" : ""} style={{ width: `${p.percent}%` }} /></div>
                </div>
              ))}
            </div>
          </div>
        </>
      )}
    </Shell>
  );
}
