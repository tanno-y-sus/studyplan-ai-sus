"use client";

import { useMemo } from "react";
import { Button } from "@/components/ui";

interface TimeSlot {
  date: string;
  hour: number;
  minute: number;
  status: "available" | "unavailable" | "working_hours";
}

interface ScheduleTimesheetFormProps {
  startDate: string;
  endDate: string;
  value: TimeSlot[];
  onChange: (slots: TimeSlot[]) => void;
}

const BUSINESS_HOURS_START = 9;
const BUSINESS_HOURS_END = 18;
const HOURS = Array.from({ length: 24 }, (_, i) => i);
const MINUTES = [0, 30];

function dateRange(start: string, end: string): string[] {
  const dates: string[] = [];
  const current = new Date(start);
  const endDate = new Date(end);
  while (current <= endDate) {
    dates.push(current.toISOString().split("T")[0]);
    current.setDate(current.getDate() + 1);
  }
  return dates;
}

function getStatusColor(status: string): string {
  switch (status) {
    case "available":
      return "bg-white border-slate-300 hover:bg-blue-50";
    case "unavailable":
      return "bg-red-100 border-red-300 hover:bg-red-200";
    case "working_hours":
      return "bg-slate-100 border-slate-300 cursor-not-allowed";
    default:
      return "bg-slate-50 border-slate-200";
  }
}

function getStatusLabel(status: string): string {
  switch (status) {
    case "available":
      return "利用可";
    case "unavailable":
      return "予定あり";
    case "working_hours":
      return "業務時間";
    default:
      return "";
  }
}

export function ScheduleTimesheetForm({ startDate, endDate, value, onChange }: ScheduleTimesheetFormProps) {
  const dates = useMemo(() => dateRange(startDate, endDate), [startDate, endDate]);

  const slotMap = useMemo(
    () =>
      new Map(value.map((s) => [`${s.date}-${s.hour}-${s.minute}`, s])),
    [value],
  );

  const getSlot = (date: string, hour: number, minute: number): TimeSlot => {
    const key = `${date}-${hour}-${minute}`;
    const existing = slotMap.get(key);
    if (existing) return existing;

    const isBusinessHours = hour >= BUSINESS_HOURS_START && hour < BUSINESS_HOURS_END;
    return {
      date,
      hour,
      minute,
      status: isBusinessHours ? "working_hours" : "working_hours",
    };
  };

  const toggleSlot = (date: string, hour: number, minute: number) => {
    const key = `${date}-${hour}-${minute}`;
    const slot = getSlot(date, hour, minute);
    const isBusinessHours = hour >= BUSINESS_HOURS_START && hour < BUSINESS_HOURS_END;

    // 業務時間は操作できない
    if (slot.status === "working_hours" && isBusinessHours) {
      return;
    }

    let newStatus: TimeSlot["status"];
    if (slot.status === "working_hours") {
      newStatus = "available";
    } else if (slot.status === "available") {
      newStatus = "unavailable";
    } else {
      newStatus = isBusinessHours ? "working_hours" : "available";
    }

    const updated = value.filter((s) => `${s.date}-${s.hour}-${s.minute}` !== key);
    updated.push({
      date,
      hour,
      minute,
      status: newStatus,
    });
    onChange(updated.sort((a, b) => `${a.date}-${a.hour}-${a.minute}`.localeCompare(`${b.date}-${b.hour}-${b.minute}`)));
  };

  const setAllAvailable = (date: string) => {
    const updated = value.filter((s) => s.date !== date);
    for (const hour of HOURS) {
      for (const minute of MINUTES) {
        updated.push({
          date,
          hour,
          minute,
          status: hour >= BUSINESS_HOURS_START && hour < BUSINESS_HOURS_END ? "working_hours" : "available",
        });
      }
    }
    onChange(updated.sort((a, b) => `${a.date}-${a.hour}-${a.minute}`.localeCompare(`${b.date}-${b.hour}-${b.minute}`)));
  };

  const setAllUnavailable = (date: string) => {
    const updated = value.filter((s) => s.date !== date);
    onChange(updated);
  };

  const dayOfWeekLabel = (date: string): string => {
    const d = new Date(date);
    return ["日", "月", "火", "水", "木", "金", "土"][d.getDay()];
  };

  return (
    <div className="flex flex-col gap-4">
      <div className="flex gap-3 text-xs font-bold">
        <div className="flex items-center gap-2">
          <div className="h-6 w-6 border border-slate-300 bg-white"></div>
          <span>利用可能</span>
        </div>
        <div className="flex items-center gap-2">
          <div className="h-6 w-6 border border-red-300 bg-red-100"></div>
          <span>予定あり</span>
        </div>
        <div className="flex items-center gap-2">
          <div className="h-6 w-6 border border-slate-300 bg-slate-100"></div>
          <span>業務時間（灰色をクリックで利用可に）</span>
        </div>
      </div>

      <div className="overflow-x-auto rounded-lg border border-slate-200">
        <table className="border-collapse text-xs">
          <thead>
            <tr>
              <th className="sticky left-0 w-16 border border-slate-200 bg-slate-50 p-2 text-left font-bold">時刻</th>
              {dates.map((date) => (
                <th key={date} className="border border-slate-200 bg-slate-50 p-1 font-bold">
                  <div className="text-xs">{date}</div>
                  <div className="text-xs text-slate-500">{dayOfWeekLabel(date)}</div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {HOURS.map((hour) =>
              MINUTES.map((minute) => (
                <tr key={`${hour}-${minute}`}>
                  <td className="sticky left-0 border border-slate-200 bg-slate-50 p-2 font-bold">
                    {String(hour).padStart(2, "0")}:{String(minute).padStart(2, "0")}
                  </td>
                  {dates.map((date) => {
                    const slot = getSlot(date, hour, minute);
                    return (
                      <td key={`${date}-${hour}-${minute}`} className="border border-slate-200 p-0">
                        <button
                          type="button"
                          onClick={() => toggleSlot(date, hour, minute)}
                          className={`h-8 w-14 border ${getStatusColor(slot.status)} text-[10px] font-bold`}
                          title={getStatusLabel(slot.status)}
                          disabled={slot.status === "working_hours" && hour >= BUSINESS_HOURS_START && hour < BUSINESS_HOURS_END}
                        >
                          {slot.status === "working_hours" ? "" : getStatusLabel(slot.status)}
                        </button>
                      </td>
                    );
                  })}
                </tr>
              )),
            )}
          </tbody>
        </table>
      </div>

      <div className="flex flex-wrap gap-2">
        {dates.map((date) => (
          <div key={date} className="flex gap-2">
            <Button variant="secondary" className="text-xs px-2 py-1 h-8" onClick={() => setAllAvailable(date)}>
              {date} すべて利用可
            </Button>
            <Button variant="secondary" className="text-xs px-2 py-1 h-8" onClick={() => setAllUnavailable(date)}>
              {date} すべて不可
            </Button>
          </div>
        ))}
      </div>
    </div>
  );
}
