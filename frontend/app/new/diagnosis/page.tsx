"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { api, DiagnosisResult, Question } from "@/lib/api";
import { useConditions } from "@/lib/wizard";

export default function Diagnosis() {
  const router = useRouter();
  const { c, update, ready } = useConditions();
  const [qs, setQs] = useState<Question[]>([]);
  const [reviewed, setReviewed] = useState(true);
  const [idx, setIdx] = useState(0);
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!ready) return;
    if (!c.topic_id) return setError("先に学習条件を入力してください。");
    api<{ reviewed: boolean; questions: Question[] }>(
      `/diagnosis/${c.topic_id}?topic_name=${encodeURIComponent(c.topic_name)}&current_level=${c.current_level}&target_level=${c.target_level}`,
    )
      .then((r) => { setQs(r.questions); setReviewed(r.reviewed); })
      .catch((e) => setError(e.message));
  }, [ready]); // eslint-disable-line react-hooks/exhaustive-deps

  const q = qs[idx];
  // 最終問題の「提案へ」:AI が回答を評価し、推定レベルと苦手分野を条件に反映して提案ページへ進む
  const finish = async () => {
    setBusy(true);
    try {
      const r = await api<DiagnosisResult>("/diagnosis/result", {
        json: {
          topic_id: c.topic_id, topic_name: c.topic_name, declared_level: c.current_level, questions: qs,
          answers: Object.entries(answers).map(([question_id, choice]) => ({ question_id, choice })),
        },
      });
      update({ current_level: Math.min(r.estimated_level, c.target_level - 1), weak_areas: r.weak_areas });
      router.push("/new/proposal");
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  };

  const right = <Link href="/new/proposal"><b>スキップして提案へ</b></Link>;

  if (error)
    return (
      <Shell active="new" crumb="2. スキル診断" right={right}>
        <div className="quiz">
          <div className="notice err">{error}</div>
          <p><Link href="/new">← 条件入力に戻る</Link></p>
        </div>
      </Shell>
    );

  if (!q)
    return (
      <Shell active="new" crumb="2. スキル診断" right={right}>
        <div className="quiz muted">問題を読み込み中…</div>
      </Shell>
    );

  return (
    <Shell active="new" crumb="2. スキル診断" right={right}>
      <div className="quiz">
        <div className="card">
          <div className="row" style={{ marginTop: 0 }}>
            <span className="badge catalog">{c.topic_name}</span>
            <span className="muted">問題 {idx + 1} / {qs.length}</span>
          </div>
          <div className="prog"><i style={{ width: `${((idx + 1) / qs.length) * 100}%` }} /></div>
          <div className="muted" style={{ fontSize: 12 }}>Lv{q.level} 相当の問題</div>
          <div className="q">{q.text}</div>
          {q.choices.map((ch, i) => (
            <button key={i} className={`choice ${answers[q.id] === i ? "on" : ""}`}
              onClick={() => setAnswers({ ...answers, [q.id]: i })}>
              {String.fromCharCode(65 + i)}. {ch}
            </button>
          ))}
          <div className="row">
            <button className="btn" disabled={idx === 0} onClick={() => setIdx(idx - 1)}>前へ</button>
            {idx < qs.length - 1 ? (
              <button className="btn primary" disabled={answers[q.id] === undefined} onClick={() => setIdx(idx + 1)}>次へ</button>
            ) : (
              <button className="btn primary" disabled={answers[q.id] === undefined || busy} onClick={finish}>{busy ? "AI が評価中…" : "提案へ"}</button>
            )}
          </div>
        </div>
        <div className="notice ai">
          <b>診断について</b>　結果は AI が評価し、学習プランの開始レベルと教材選定に反映します。
          {reviewed ? "問題は育成担当がレビューしたものです。" : "この問題は AI が自動生成したもので、育成担当のレビュー前です。"}
        </div>
      </div>
    </Shell>
  );
}
