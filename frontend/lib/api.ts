export type Conditions = {
  topic_id: string;
  topic_name: string;
  current_level: number;
  target_level: number;
  start_date: string;
  end_date: string;
  hours_per_day: number;
  excluded_weekdays: number[];
  goal: string;
  weak_areas: string[];
};

export type Topic = { id: string; name: string; source: "catalog" | "ai"; broad: boolean };

export type Availability = {
  working_days: number;
  skipped_days: number;
  total_hours: number;
  study_hours: number;
  review_hours: number;
  buffer_hours: number;
  need_low: number;
  need_high: number;
  status: "ok" | "warn";
  message: string;
};

export type Material = {
  title: string;
  url: string | null;
  hours: number;
  tags?: string[];
  note?: string;
  kind: "catalog" | "ai_suggested" | "ai_generated";
};

export type Block = { kind: "study" | "review" | "buffer"; title: string; hours: number };
export type Day = { date: string; weekday: string; blocks: Block[] };

export type Proposal = {
  title: string;
  availability: Availability;
  materials: Material[];
  schedule: Day[];
  weekly: { week: number; title: string; hours: number }[];
  ai_provider: string;
};

export type Question = { id: string; level: number; text: string; choices: string[]; answer: number };
export type DiagnosisResult = {
  estimated_level: number;
  declared_level: number;
  correct: number;
  total: number;
  message: string;
  weak_areas: string[];
  strong_areas: string[];
  evaluated_by: "ai" | "rule";
};

export async function api<T>(path: string, init?: RequestInit & { json?: unknown }): Promise<T> {
  const res = await fetch(`/api${path}`, {
    ...init,
    method: init?.json !== undefined ? "POST" : init?.method,
    headers: { "Content-Type": "application/json" },
    body: init?.json !== undefined ? JSON.stringify(init.json) : undefined,
  });
  if (!res.ok) {
    let msg = `エラー (${res.status})`;
    try {
      const d = await res.json();
      if (typeof d.detail === "string") msg = d.detail;
    } catch {}
    throw new Error(msg);
  }
  return res.json();
}

export const LEVELS: Record<number, string> = { 1: "未経験", 2: "入門", 3: "初級", 4: "中級", 5: "実務" };
export const WEEKDAYS = ["月", "火", "水", "木", "金", "土", "日"];
