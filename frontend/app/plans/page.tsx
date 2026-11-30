"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { api } from "@/lib/api";

type Row = { id: number; title: string; start_date: string; end_date: string; total_hours: number; status: string };

const STATUS: Record<string, { label: string; cls: string }> = {
  ready: { label: "学習開始前", cls: "gray" },
  active: { label: "学習中", cls: "catalog" },
  completed: { label: "完了", cls: "green" },
};

export default function Plans() {
  const [rows, setRows] = useState<Row[] | null>(null);
  const load = () => api<Row[]>("/plans").then(setRows).catch(() => setRows([]));
  useEffect(() => { load(); }, []);

  const start = async (r: Row) => {
    await api(`/plans/${r.id}/start`, { json: {} });
    load();
  };
  const remove = async (r: Row) => {
    if (!confirm(`「${r.title}」を削除します。よろしいですか？`)) return;
    await api(`/plans/${r.id}`, { method: "DELETE" });
    load();
  };

  return (
    <Shell active="plans" right={<Link href="/new"><b>＋ 新しいプランを作る</b></Link>}>
      {rows === null ? <div className="muted">読み込み中…</div> : rows.length === 0 ? (
        <div className="card">まだプランがありません。<Link href="/new">新しいプランを作る</Link></div>
      ) : (
        <div className="card">
          <table>
            <thead><tr><th>プラン</th><th>期間</th><th>総時間</th><th>状態</th><th>操作</th></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id}>
                  <td><b>{r.title}</b></td>
                  <td>{r.start_date} 〜 {r.end_date}</td>
                  <td>{r.total_hours}h</td>
                  <td><span className={`badge ${STATUS[r.status]?.cls ?? "catalog"}`}>{STATUS[r.status]?.label ?? r.status}</span></td>
                  <td>
                    <div className="actions">
                      {r.status === "ready" && <button className="btn primary sm" onClick={() => start(r)}>学習開始</button>}
                      <button className="btn danger sm" onClick={() => remove(r)}>削除</button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Shell>
  );
}
