"use client";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import Shell, { Steps } from "@/components/Shell";
import { api, Availability, LEVELS, Topic, WEEKDAYS } from "@/lib/api";
import { useConditions } from "@/lib/wizard";

export default function NewPlan() {
  const router = useRouter();
  const { c, update, ready } = useConditions();
  const [query, setQuery] = useState("");
  const [suggest, setSuggest] = useState<Topic[]>([]);
  const [open, setOpen] = useState(false);
  const [broad, setBroad] = useState(false);
  const [guide, setGuide] = useState<Record<string, string>>({});
  const [av, setAv] = useState<Availability | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (ready) setQuery(c.topic_name);
  }, [ready]); // eslint-disable-line react-hooks/exhaustive-deps

  // 単元の候補検索(入力中のみ)
  useEffect(() => {
    if (!open || !query.trim()) return setSuggest([]);
    const t = setTimeout(() => api<Topic[]>(`/topics?q=${encodeURIComponent(query)}`).then(setSuggest).catch(() => {}), 200);
    return () => clearTimeout(t);
  }, [query, open]);

  // レベル目安(単元ごと)
  useEffect(() => {
    if (!c.topic_id) return;
    api<{ guide: Record<string, string> }>(`/levels/${c.topic_id}`).then((r) => setGuide(r.guide)).catch(() => {});
  }, [c.topic_id]);

  // 総学習可能時間(条件が変わるたびに再計算)
  useEffect(() => {
    if (!ready) return;
    const t = setTimeout(() => {
      api<Availability>("/availability", {
        json: {
          start_date: c.start_date, end_date: c.end_date, hours_per_day: c.hours_per_day || 1,
          excluded_weekdays: c.excluded_weekdays, current_level: c.current_level, target_level: c.target_level,
        },
      }).then((r) => { setAv(r); setError(""); }).catch((e) => { setAv(null); setError(e.message); });
    }, 250);
    return () => clearTimeout(t);
  }, [ready, c.start_date, c.end_date, c.hours_per_day, c.excluded_weekdays, c.current_level, c.target_level]);

  const pick = (t: Topic) => {
    update({ topic_id: t.id, topic_name: t.name });
    setQuery(t.name);
    setBroad(t.broad);
    setOpen(false);
  };
  const toggleDay = (i: number) =>
    update({ excluded_weekdays: c.excluded_weekdays.includes(i) ? c.excluded_weekdays.filter((d) => d !== i) : [...c.excluded_weekdays, i] });

  const canSubmit = !!c.topic_id && !broad && c.target_level > c.current_level && !!av && av.working_days > 0;
  const pct = (h: number) => (av && av.total_hours ? (h / av.total_hours) * 100 : 0);

  return (
    <Shell active="new" crumb="1. 学習条件の入力" right={<Steps step={1} />}>
      <div className="grid2">
        <div>
          <div className="card">
            <h2>何を学習しますか?</h2>
            <label className="label">学習したい単元(IT技術)</label>
            <input
              className="input"
              placeholder="例:Python、SQL、Docker、React …"
              value={query}
              onChange={(e) => { setQuery(e.target.value); setOpen(true); update({ topic_id: "", topic_name: "" }); }}
              onFocus={() => setOpen(true)}
            />
            {open && suggest.length > 0 && (
              <div className="suggest">
                {suggest.map((t) => (
                  <button key={t.id} onClick={() => pick(t)}>
                    <span>{t.name}</span>
                    <span className={`badge ${t.source}`}>{t.source === "catalog" ? "カタログあり" : "AI探索"}</span>
                  </button>
                ))}
              </div>
            )}
            {broad && (
              <div className="notice info">
                「{c.topic_name}」は範囲が広いため、学びたいサービスや領域を選ぶと、より具体的な教材を提案できます。
              </div>
            )}
            <label className="label">学習の目的 <small>(任意)</small></label>
            <input className="input" placeholder="例:次の案件で EC2 上に Web アプリを構築する"
              value={c.goal} onChange={(e) => update({ goal: e.target.value })} />
          </div>

          <div className="card">
            <h2>現在のスキルと目標</h2>
            <label className="label">現在のレベル</label>
            <LevelPicker value={c.current_level} mode="cur" onChange={(v) => update({ current_level: v })} />
            {guide[c.current_level] && <div className="hint">Lv{c.current_level}の目安:{guide[c.current_level]}</div>}
            <label className="label">目標レベル</label>
            <LevelPicker value={c.target_level} mode="tgt" onChange={(v) => update({ target_level: v })} />
            {guide[c.target_level] && <div className="hint">Lv{c.target_level}の目安:{guide[c.target_level]}</div>}
          </div>
        </div>

        <div>
          <div className="card">
            <h2>期間と学習時間</h2>
            <div className="dates">
              <div>
                <label className="label" style={{ marginTop: 0 }}>開始日</label>
                <input type="date" className="input" value={c.start_date} onChange={(e) => update({ start_date: e.target.value })} />
              </div>
              <div>
                <label className="label" style={{ marginTop: 0 }}>終了日</label>
                <input type="date" className="input" value={c.end_date} onChange={(e) => update({ end_date: e.target.value })} />
              </div>
            </div>
            <label className="label">1日に確保できる時間 <small>(時間)</small></label>
            <input type="number" min={0.5} max={16} step={0.5} className="input" value={c.hours_per_day}
              onChange={(e) => update({ hours_per_day: parseFloat(e.target.value) || 0 })} />
            <label className="label">学習しない曜日</label>
            <div className="chips">
              {WEEKDAYS.map((w, i) => (
                <button key={w} className={`chip ${c.excluded_weekdays.includes(i) ? "off" : ""}`} onClick={() => toggleDay(i)}>
                  {w}{c.excluded_weekdays.includes(i) ? " ×" : ""}
                </button>
              ))}
            </div>
            <div className="hint">祝日・年末年始休暇は自動で除外します</div>
          </div>

          <div className="dark">
            <small>総学習可能時間</small>
            <div className="big">{av ? av.total_hours.toFixed(1) : "–"} h</div>
            {av && (
              <>
                <small>稼働 {av.working_days} 日 × {c.hours_per_day.toFixed(1)}h(祝日・休暇 {av.skipped_days} 日を除外)</small>
                <div className="bar">
                  <i className="c-study" style={{ width: `${pct(av.study_hours)}%` }} />
                  <i className="c-review" style={{ width: `${pct(av.review_hours)}%` }} />
                  <i className="c-buffer" style={{ width: `${pct(av.buffer_hours)}%` }} />
                </div>
                <div className="legend">
                  <span className="s">学習 {av.study_hours}h</span>
                  <span className="r">復習 {av.review_hours}h</span>
                  <span className="b">予備 {av.buffer_hours}h</span>
                </div>
              </>
            )}
          </div>
          {av && <div className={`notice ${av.status === "ok" ? "info" : "warn"}`}>{av.message}</div>}
          {error && <div className="notice err">{error}</div>}
          <button className="btn primary block" style={{ marginTop: 14 }} disabled={!canSubmit}
            onClick={() => { update({ weak_areas: [] }); router.push("/new/diagnosis"); }}>
            教材とスケジュールを提案してもらう
          </button>
          {!c.topic_id && <div className="hint">単元を候補から選ぶと進めます</div>}
        </div>
      </div>
    </Shell>
  );
}

function LevelPicker({ value, mode, onChange }: { value: number; mode: "cur" | "tgt"; onChange: (v: number) => void }) {
  return (
    <div className="levels">
      {[1, 2, 3, 4, 5].map((n) => (
        <button key={n} className={`lv ${value === n ? mode : ""}`} onClick={() => onChange(n)}>
          <b>Lv{n}</b>
          <span>{LEVELS[n]}</span>
        </button>
      ))}
    </div>
  );
}
