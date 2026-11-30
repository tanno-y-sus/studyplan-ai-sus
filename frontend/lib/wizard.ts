"use client";
import { useEffect, useState } from "react";
import type { Conditions } from "./api";

const KEY = "studyplan.conditions";

function ymd(d: Date) {
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

export function defaultConditions(): Conditions {
  const s = new Date();
  const e = new Date();
  e.setMonth(e.getMonth() + 1);
  return {
    topic_id: "",
    topic_name: "",
    current_level: 2,
    target_level: 3,
    start_date: ymd(s),
    end_date: ymd(e),
    hours_per_day: 2,
    excluded_weekdays: [5, 6],
    goal: "",
    weak_areas: [],
  };
}

/** 画面間(条件入力 → 診断 → 提案)で条件を引き継ぐ。sessionStorage に保存。 */
export function useConditions() {
  const [c, setC] = useState<Conditions>(defaultConditions);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    try {
      const raw = sessionStorage.getItem(KEY);
      if (raw) setC({ ...defaultConditions(), ...JSON.parse(raw) });
    } catch {}
    setReady(true);
  }, []);

  const update = (patch: Partial<Conditions>) =>
    setC((prev) => {
      const next = { ...prev, ...patch };
      try {
        sessionStorage.setItem(KEY, JSON.stringify(next));
      } catch {}
      return next;
    });

  return { c, update, ready };
}
