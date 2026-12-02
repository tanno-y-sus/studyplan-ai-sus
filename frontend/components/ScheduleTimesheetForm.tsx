"use client";

// S03 学習できる時間帯の入力（Outlook の予定表のような週表示）
// - 営業日の 9:00〜18:00 は、初期値で「学習できる」
// - 学習できない時間だけ、ドラッグ（またはクリック）で「予定あり」にする
// - 定時外と土日・祝日・年末年始は灰色（休みの日は「学習する」で学習日にできる）

import { useEffect, useMemo, useRef, useState } from "react";

import { Button } from "@/components/ui";
import { tr } from "@/lib/i18n";

export const WORK_START = 9;
export const WORK_END = 18;
const VIEW_START = 8; // 表に出す時間（前後1時間は灰色で見せる）
const VIEW_END = 19;
const WEEKDAYS = ["日", "月", "火", "水", "木", "金", "土"];

export interface WorkCalendarDay {
  date: string;
  workday: boolean;
  holiday: string | null;
}

/** busy：予定ありの30分枠（"YYYY-MM-DD HH:MM"）、extraDays：休みの日のうち学習する日 */
export interface ScheduleValue {
  busy: string[];
  extraDays: string[];
}

export interface LearnableSlot {
  date: string;
  hour: number;
  minute: number;
}

const pad = (n: number) => String(n).padStart(2, "0");
const slotKey = (date: string, hour: number, minute: number) => `${date} ${pad(hour)}:${pad(minute)}`;

/** 9:00〜18:00 の30分枠（18:00 開始の枠は含まない） */
const WORK_SLOTS: [number, number][] = [];
for (let h = WORK_START; h < WORK_END; h++) WORK_SLOTS.push([h, 0], [h, 30]);
const VIEW_SLOTS: [number, number][] = [];
for (let h = VIEW_START; h < VIEW_END; h++) VIEW_SLOTS.push([h, 0], [h, 30]);
const isWorkTime = (h: number) => h >= WORK_START && h < WORK_END;

function addDays(date: string, n: number): string {
  const [y, m, d] = date.split("-").map(Number);
  const t = new Date(Date.UTC(y, m - 1, d + n));
  return t.toISOString().slice(0, 10);
}
function weekday(date: string): number {
  const [y, m, d] = date.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d)).getUTCDay();
}
function mondayOf(date: string): string {
  return addDays(date, -((weekday(date) + 6) % 7));
}
const md = (date: string) => `${Number(date.slice(5, 7))}/${Number(date.slice(8, 10))}`;

/** 学習日か（営業日、または休みの日で「学習する」にした日） */
function isStudyDay(day: WorkCalendarDay | undefined, extra: Set<string>): boolean {
  return !!day && (day.workday || extra.has(day.date));
}

/** 送信用：学習できる30分枠の一覧 */
export function learnableSlots(days: WorkCalendarDay[], value: ScheduleValue): LearnableSlot[] {
  const busy = new Set(value.busy);
  const extra = new Set(value.extraDays);
  const out: LearnableSlot[] = [];
  for (const day of days) {
    if (!isStudyDay(day, extra)) continue;
    for (const [hour, minute] of WORK_SLOTS) {
      if (!busy.has(slotKey(day.date, hour, minute))) out.push({ date: day.date, hour, minute });
    }
  }
  return out;
}

function dayHours(date: string, busy: Set<string>): number {
  return WORK_SLOTS.filter(([h, m]) => !busy.has(slotKey(date, h, m))).length / 2;
}

interface Props {
  startDate: string;
  endDate: string;
  days: WorkCalendarDay[];
  value: ScheduleValue;
  onChange: (value: ScheduleValue) => void;
}

export function ScheduleTimesheetForm({ startDate, endDate, days, value, onChange }: Props) {
  const byDate = useMemo(() => new Map(days.map((d) => [d.date, d])), [days]);
  const [weekStart, setWeekStart] = useState(() => mondayOf(startDate));
  useEffect(() => setWeekStart(mondayOf(startDate)), [startDate]);
  const firstWeek = mondayOf(startDate);
  const lastWeek = mondayOf(endDate);
  const week = Array.from({ length: 7 }, (_, i) => addDays(weekStart, i));

  // ドラッグ中は ref の最新値を使う（素早く動かしても枠が抜けないように）
  const busyRef = useRef(new Set(value.busy));
  const drag = useRef<{ mode: "add" | "remove" } | null>(null);
  if (!drag.current) busyRef.current = new Set(value.busy);
  const busy = drag.current ? busyRef.current : new Set(value.busy);
  const extra = new Set(value.extraDays);

  const commit = (next: Set<string>) => {
    busyRef.current = next;
    onChange({ ...value, busy: [...next].sort() });
  };
  const paint = (key: string) => {
    const mode = drag.current?.mode;
    const has = busyRef.current.has(key);
    if ((mode === "add" && has) || (mode === "remove" && !has)) return;
    const next = new Set(busyRef.current);
    if (mode === "add") next.add(key);
    else next.delete(key);
    commit(next);
  };
  const cellAt = (x: number, y: number) =>
    (document.elementFromPoint(x, y) as HTMLElement | null)?.closest<HTMLElement>("[data-slot]") ?? null;

  const onPointerDown = (e: React.PointerEvent) => {
    const cell = cellAt(e.clientX, e.clientY);
    if (!cell) return;
    e.preventDefault();
    const key = cell.dataset.slot!;
    drag.current = { mode: busyRef.current.has(key) ? "remove" : "add" };
    paint(key);
  };
  const onPointerMove = (e: React.PointerEvent) => {
    if (!drag.current) return;
    const cell = cellAt(e.clientX, e.clientY);
    if (cell) paint(cell.dataset.slot!);
  };
  const endDrag = () => {
    if (!drag.current) return;
    drag.current = null;
    onChange({ ...value, busy: [...busyRef.current].sort() });
  };

  const toggleAllDay = (date: string) => {
    const keys = WORK_SLOTS.map(([h, m]) => slotKey(date, h, m));
    const allBusy = keys.every((k) => busy.has(k));
    const next = new Set(busy);
    keys.forEach((k) => (allBusy ? next.delete(k) : next.add(k)));
    commit(next);
  };
  const toggleExtraDay = (date: string) => {
    const next = new Set(extra);
    if (next.has(date)) next.delete(date);
    else next.add(date);
    onChange({ ...value, extraDays: [...next].sort() });
  };

  // 毎日の予定（例：昼休み 12:00〜13:00）
  const [repFrom, setRepFrom] = useState("12:00");
  const [repTo, setRepTo] = useState("13:00");
  const timeOptions = [...WORK_SLOTS.map(([h, m]) => `${pad(h)}:${pad(m)}`), `${pad(WORK_END)}:00`];
  const addRepeating = () => {
    if (repTo <= repFrom) return;
    const next = new Set(busy);
    for (const day of days) {
      if (!isStudyDay(day, extra)) continue;
      for (const [h, m] of WORK_SLOTS) {
        const t = `${pad(h)}:${pad(m)}`;
        if (t >= repFrom && t < repTo) next.add(slotKey(day.date, h, m));
      }
    }
    commit(next);
  };
  const clearAll = () => commit(new Set());

  return (
    <div className="flex flex-col gap-3">
      <p className="text-xs leading-relaxed text-slate-600">
        {tr("平日の")} <b>9:00〜18:00</b> {tr("は、はじめから「学習できる」になっています。会議や作業など")}
        <b>{tr("学習できない時間だけ")}</b>{tr("、表をドラッグ（またはクリック）して「予定あり」にしてください。予定ありの上をもう一度なぞると消せます。")}
      </p>

      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1">
          <Button variant="secondary" className="h-8 px-2 text-xs" disabled={weekStart <= firstWeek} onClick={() => setWeekStart(addDays(weekStart, -7))}>
            {tr("◀ 前の週")}
          </Button>
          <span className="min-w-[7.5rem] text-center text-sm font-bold">
            {md(week[0])}〜{md(week[6])}
          </span>
          <Button variant="secondary" className="h-8 px-2 text-xs" disabled={weekStart >= lastWeek} onClick={() => setWeekStart(addDays(weekStart, 7))}>
            {tr("次の週 ▶")}
          </Button>
        </div>
        <div className="flex flex-wrap items-center gap-3 text-[11px] text-slate-600">
          <Legend className="border border-slate-300 bg-white">{tr("学習できる")}</Legend>
          <Legend className="bg-blue-600">{tr("予定あり")}</Legend>
          <Legend className="bg-slate-200">{tr("定時外・休み")}</Legend>
        </div>
      </div>

      <div className="overflow-hidden rounded-lg border border-slate-200">
        <div
          className="grid select-none text-[11px]"
          style={{ gridTemplateColumns: "40px repeat(7, minmax(0, 1fr))", touchAction: "none" }}
          onPointerDown={onPointerDown}
          onPointerMove={onPointerMove}
          onPointerUp={endDrag}
          onPointerCancel={endDrag}
          onPointerLeave={endDrag}
        >
          {/* 見出し */}
          <div className="sticky left-0 z-10 border-b border-slate-200 bg-slate-50" />
          {week.map((date) => {
            const day = byDate.get(date);
            const inPeriod = !!day;
            const study = isStudyDay(day, extra);
            const wd = weekday(date);
            return (
              <div key={date} className="flex flex-col items-center gap-0.5 border-b border-l border-slate-200 bg-slate-50 px-0.5 py-1.5 text-center">
                <span className={`font-bold leading-tight ${wd === 0 || day?.holiday ? "text-red-600" : wd === 6 ? "text-blue-700" : "text-slate-700"}`}>
                  {md(date)}
                  <span className="block sm:inline">{tr("（")}{tr(WEEKDAYS[wd])}{tr("）")}</span>
                </span>
                {!inPeriod ? (
                  <span className="text-[10px] text-slate-400">{tr("期間外")}</span>
                ) : (
                  <>
                    <span className="h-3.5 truncate text-[10px] text-slate-500">{day.holiday ?? ""}</span>
                    <span className={`text-[10px] font-bold ${study ? "text-blue-700" : "text-slate-400"}`}>
                      {study ? `${dayHours(date, busy)}h` : tr("休み")}
                    </span>
                    {day.workday ? (
                      <button type="button" onClick={() => toggleAllDay(date)} className="rounded px-1 text-[10px] text-slate-500 hover:bg-slate-200">
                        {WORK_SLOTS.every(([h, m]) => busy.has(slotKey(date, h, m))) ? tr("戻す") : tr("終日予定")}
                      </button>
                    ) : (
                      <button type="button" onClick={() => toggleExtraDay(date)} className="rounded px-1 text-[10px] text-blue-600 hover:bg-blue-50">
                        {extra.has(date) ? tr("休みに") : tr("学習する")}
                      </button>
                    )}
                  </>
                )}
              </div>
            );
          })}

          {/* 30分ごとの行 */}
          {VIEW_SLOTS.map(([hour, minute], row) => (
            <Row key={`${hour}-${minute}`}>
              <div className={`sticky left-0 z-10 bg-white pr-1 text-right text-slate-500 ${minute === 0 ? "border-t border-slate-200" : ""}`}>
                {minute === 0 ? `${hour}:00` : ""}
              </div>
              {week.map((date) => {
                const day = byDate.get(date);
                const usable = isStudyDay(day, extra) && isWorkTime(hour);
                const key = slotKey(date, hour, minute);
                const isBusy = usable && busy.has(key);
                const prev = row > 0 ? VIEW_SLOTS[row - 1] : null;
                const next = row < VIEW_SLOTS.length - 1 ? VIEW_SLOTS[row + 1] : null;
                const prevBusy = !!prev && busy.has(slotKey(date, prev[0], prev[1])) && isWorkTime(prev[0]);
                const nextBusy = !!next && busy.has(slotKey(date, next[0], next[1])) && isWorkTime(next[0]);
                const line = minute === 0 ? "border-t border-slate-200" : "border-t border-dashed border-slate-100";
                // 続いている予定ありの中は線を出さず、1つのブロックに見せる
                const border = isBusyCell(busy, byDate, extra, date, hour, minute) && prevBusy ? "border-t border-transparent" : line;
                if (!usable) {
                  return <div key={date} className={`h-5 border-l border-slate-200 bg-slate-200/70 ${border}`} />;
                }
                return (
                  <div
                    key={date}
                    data-slot={key}
                    title={`${md(date)} ${pad(hour)}:${pad(minute)} ${isBusy ? tr("予定あり") : tr("学習できる")}`}
                    className={`h-5 cursor-pointer border-l border-slate-200 px-0.5 ${border} ${isBusy ? "" : "bg-white hover:bg-blue-50"}`}
                  >
                    {isBusy && (
                      <div
                        className={`bg-blue-600 px-1 text-[10px] font-bold leading-5 text-white ${prevBusy ? "-mt-px h-[calc(100%+1px)]" : "h-full rounded-t"} ${nextBusy ? "" : "rounded-b"}`}
                      >
                        {prevBusy ? "" : tr("予定あり")}
                      </div>
                    )}
                  </div>
                );
              })}
            </Row>
          ))}
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2 rounded-lg bg-slate-50 p-2.5 text-xs">
        <span className="font-bold">{tr("毎日の予定")}</span>
        <select value={repFrom} onChange={(e) => setRepFrom(e.target.value)} className="h-8 rounded border border-slate-300 px-1" aria-label={tr("毎日の予定の開始")}>
          {timeOptions.slice(0, -1).map((t) => <option key={t}>{t}</option>)}
        </select>
        〜
        <select value={repTo} onChange={(e) => setRepTo(e.target.value)} className="h-8 rounded border border-slate-300 px-1" aria-label={tr("毎日の予定の終了")}>
          {timeOptions.slice(1).map((t) => <option key={t}>{t}</option>)}
        </select>
        <Button variant="secondary" className="h-8 px-2 text-xs" disabled={repTo <= repFrom} onClick={addRepeating}>
          {tr("学習日すべてに入れる")}
        </Button>
        <span className="text-slate-500">{tr("（昼休み・定例会議など）")}</span>
        <button type="button" onClick={clearAll} className="ml-auto text-red-600 hover:underline">
          {tr("予定をすべて消す")}
        </button>
      </div>
    </div>
  );
}

function isBusyCell(
  busy: Set<string>,
  byDate: Map<string, WorkCalendarDay>,
  extra: Set<string>,
  date: string,
  hour: number,
  minute: number,
): boolean {
  return isStudyDay(byDate.get(date), extra) && isWorkTime(hour) && busy.has(slotKey(date, hour, minute));
}

function Row({ children }: { children: React.ReactNode }) {
  return <>{children}</>;
}

function Legend({ className, children }: { className: string; children: React.ReactNode }) {
  return (
    <span className="flex items-center gap-1">
      <span className={`inline-block h-3 w-3 rounded-sm ${className}`} />
      {children}
    </span>
  );
}
