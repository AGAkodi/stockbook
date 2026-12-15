"use client";

import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

export type DayBar = { label: string; value: number; display: string; window: string; tone: "gap" | "ok" | "check" };

// One series. The gap day carries the colour; everything else stays in the neutral ramp.
const FILL = { gap: "url(#gapFill)", check: "#f59e0b", ok: "#c7dcf6" };

function short(n: number): string {
  return Math.abs(n) >= 1000 ? `₦${Math.round(n / 1000)}k` : `₦${n}`;
}

function Tip({ active, payload }: { active?: boolean; payload?: { payload: DayBar }[] }) {
  if (!active || !payload?.length) return null;
  const d = payload[0].payload;
  return (
    <div className="rounded-[8px] border border-black/8 bg-white px-3 py-2 text-[12px] shadow-[0_8px_24px_rgba(0,0,0,0.06)]">
      <p className="text-text-3">{d.window}</p>
      <p className="mt-0.5 font-mono text-[13px] tabular-nums text-text-1">{d.display}</p>
    </div>
  );
}

export function GapByDay({ data }: { data: DayBar[] }) {
  if (!data.length) {
    return <p className="grid h-[300px] place-items-center text-[14px] text-text-3">No stock checks in the last 7 days</p>;
  }
  // Keep a visible floor so a ₦0 day still reads as a checked day, not a missing one.
  const max = Math.max(...data.map((d) => d.value), 1000);
  const rows = data.map((d) => ({ ...d, plot: d.value > 0 ? d.value : max * 0.012 }));
  return (
    <div className="h-[300px] w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} margin={{ top: 8, right: 0, left: -12, bottom: 0 }} barCategoryGap="28%">
          <defs>
            <linearGradient id="gapFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#fb923c" />
              <stop offset="100%" stopColor="#ea580c" />
            </linearGradient>
          </defs>
          <CartesianGrid vertical={false} stroke="rgba(15,37,71,0.06)" />
          <XAxis
            dataKey="label" axisLine={false} tickLine={false} interval={0}
            tick={{ fontSize: 12, fill: "#66758f", fontFamily: "var(--font-geist-mono)" }}
          />
          <YAxis
            tickFormatter={short} axisLine={false} tickLine={false} width={56}
            tick={{ fontSize: 12, fill: "#66758f", fontFamily: "var(--font-geist-mono)" }}
          />
          <Tooltip content={<Tip />} cursor={{ fill: "rgba(37,99,235,0.05)" }} />
          <Bar dataKey="plot" radius={[6, 6, 2, 2]} isAnimationActive={false}>
            {rows.map((d) => <Cell key={d.label + d.window} fill={FILL[d.tone]} />)}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
