"use client";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import Shell, { Steps } from "@/components/Shell";
import { api, Proposal } from "@/lib/api";
import { useConditions } from "@/lib/wizard";

const KIND_LABEL = { catalog: "カタログ", ai_suggested: "AI提案(未レビュー)", ai_generated: "AI生成" } as const;
const KIND_CLASS = { catalog: "catalog", ai_suggested: "ai", ai_generated: "ai" } as const;

export default function ProposalPage() {
  const router = useRouter();
  const { c, ready } = useConditions();
  const [p, setP] = useState<Proposal | null>(null);
  const [error, setError] = useState("");
  const [week, setWeek] = useState(0);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!ready) return;
    if (!c.topic_id) return setError("学習条件が未入力です。");
    api<Proposal>("/plan/propose", { json: c }).then(setP).catch((e) => setError(e.message));
  }, [ready]); // eslint-disable-line react-hooks/exhaustive-deps

  // スケジュールを週ごと(開始日基準)に分割
  const weeks = useMemo(() => {
    if (!p) return [];
    const start = new Date(c.start_date + "T00:00:00").getTime();
    const out: Proposal["schedule"][] = [];
    for (const d of p.schedule) {
      const w = Math.floor((new Date(d.date + "T00:00:00").getTime() - start) / 86400000 / 7);
      (out[w] ||= []).push(d);
    }
    return out.map((x) => x || []);
  }, [p, c.start_date]);

  const confirm = async () => {
    if (!p) return;
    setSaving(true);
    try {
      await api("/plans", { json: { conditions: c, proposal: p } });
      router.push("/plans");
    } catch (e) {
      setError((e as Error).message);
      setSaving(false);
    }
  };

  const right = (
    <>
      <button className="btn" onClick={() => router.push("/new")}>条件を変更</button>
      <button className="btn primary" disabled={!p || saving} onClick={confirm}>このプランで確定</button>
    </>
  );

  if (error)
    return (
      <Shell active="new" crumb="3. 提案の確認" right={right}>
        <div className="notice err">{error}</div>
      </Shell>
    );
  if (!p)
    return (
      <Shell active="new" crumb="3. 提案の確認" right={right}>
        <div className="muted">AI が教材とスケジュールを作成中…</div>
      </Shell>
    );

  const av = p.availability;
  const pct = (h: number) => (av.total_hours ? (h / av.total_hours) * 100 : 0);
  const hasAi = p.materials.some((m) => m.kind !== "catalog");
  const wk = weeks[week] ?? [];
  const fmt = (iso: string) => iso.slice(5).replace("-", "/");

  return (
    <Shell active="new" crumb="3. 提案の確認" right={right}>
      <div className="ph">
        <div>
          <h1>{p.title}</h1>
          <div className="muted">
            {fmt(c.start_date)}〜{fmt(c.end_date)} ・ 稼働 {av.working_days} 日 ・ 1日 {c.hours_per_day.toFixed(1)}h ・ 総学習可能時間 {av.total_hours.toFixed(1)}h
          </div>
        </div>
        <div style={{ width: 360 }}>
          <div className="bar" style={{ background: "#e5e7eb" }}>
            <i className="c-study" style={{ width: `${pct(av.study_hours)}%` }} />
            <i className="c-review" style={{ width: `${pct(av.review_hours)}%` }} />
            <i className="c-buffer" style={{ width: `${pct(av.buffer_hours)}%` }} />
          </div>
          <div className="legend">
            <span className="s">学習 {av.study_hours}h</span>
            <span className="r">復習 {av.review_hours}h</span>
            <span className="b">予備 {av.buffer_hours}h</span>
          </div>
        </div>
      </div>

      <div className="grid2" style={{ gridTemplateColumns: "minmax(0,1fr) minmax(0,1.1fr)" }}>
        <div>
          <h2 style={{ fontSize: 16 }}>おすすめ教材({p.materials.length}件)</h2>
          {p.materials.map((m, i) => (
            <div className="card mat" key={i} style={{ marginBottom: 12 }}>
              <div className="no">{i + 1}</div>
              <div className="body">
                <div className="ttl">
                  {m.title}
                  <span className={`badge ${KIND_CLASS[m.kind]}`}>{KIND_LABEL[m.kind]}</span>
                </div>
                {m.url && (
                  <div style={{ fontSize: 12, wordBreak: "break-all" }}>
                    <a href={m.url} target="_blank" rel="noreferrer">{m.url.replace(/^https?:\/\//, "")}</a>
                  </div>
                )}
                {m.tags?.map((t) => <span className="tag" key={t}>{t}</span>)}
                {m.note && <div className="hint">{m.note}</div>}
              </div>
              <div className="hrs">{m.hours}h</div>
            </div>
          ))}
          {hasAi && (
            <div className="notice ai">
              「AI提案」「AI生成」の教材は自動で選んだもので、育成担当のレビュー前です。AI提案の URL は実在確認済みです。
            </div>
          )}
        </div>

        <div>
          <div className="card">
            <div className="row" style={{ marginTop: 0, alignItems: "center" }}>
              <h2 style={{ margin: 0 }}>スケジュール(第{week + 1}週)</h2>
              <span>
                <button className="btn" disabled={week === 0} onClick={() => setWeek(week - 1)}>◀</button>{" "}
                <button className="btn" disabled={week >= weeks.length - 1} onClick={() => setWeek(week + 1)}>▶</button>
              </span>
            </div>
            <div className="week" style={{ marginTop: 14 }}>
              {wk.map((d) => (
                <div className="day" key={d.date}>
                  <h4>{fmt(d.date)} {d.weekday}</h4>
                  {d.blocks.map((b, i) => (
                    <div key={i} className={`blk ${b.kind}`}>{b.title} {b.hours}h</div>
                  ))}
                </div>
              ))}
            </div>
            <div className="legend" style={{ marginTop: 12 }}>
              <span className="s">学習</span><span className="r">復習</span><span className="b">予備</span>
            </div>

            <h3 style={{ fontSize: 14, marginTop: 20 }}>週ごとの内訳</h3>
            <table>
              <thead><tr><th>週</th><th>内容</th><th>時間</th></tr></thead>
              <tbody>
                {p.weekly.map((w) => (
                  <tr key={w.week}><td>{w.week}</td><td>{w.title}</td><td>{w.hours}h</td></tr>
                ))}
              </tbody>
            </table>
          </div>
          {av.status === "warn" && <div className="notice warn">{av.message}</div>}
        </div>
      </div>
    </Shell>
  );
}
