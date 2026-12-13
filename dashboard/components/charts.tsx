"use client";

import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

export type ChartBar = { label: string; value: number; display: string; tone: "gap" | "ok" | "check" };

const COLORS = { gap: "#dc2626", ok: "#16a34a", check: "#d97706" };

function short(n: number): string {
  const a = Math.abs(n);
  return a >= 1000 ? `₦${Math.round(n / 1000)}k` : `₦${n}`;
}

export function BarsChart({
  data, layout = "vertical", name = "Gap",
}: { data: ChartBar[]; layout?: "vertical" | "horizontal"; name?: string }) {
  if (!data.length) {
    return <p className="py-10 text-center text-sm text-muted-foreground">Nothing to show yet.</p>;
  }
  const horizontal = layout === "horizontal";
  return (
    <div className="h-64 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} layout={horizontal ? "vertical" : "horizontal"}
          margin={{ top: 8, right: 12, left: horizontal ? 8 : -8, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" vertical={horizontal} horizontal={!horizontal} />
          {horizontal ? (
            <>
              <XAxis type="number" tickFormatter={short} fontSize={12} />
              <YAxis type="category" dataKey="label" width={80} fontSize={12} />
            </>
          ) : (
            <>
              <XAxis dataKey="label" fontSize={12} interval={0} />
              <YAxis tickFormatter={short} fontSize={12} />
            </>
          )}
          <Tooltip
            formatter={(_v, _n, item) => [(item.payload as ChartBar).display, name]}
            cursor={{ fill: "rgba(0,0,0,0.04)" }}
          />
          <Bar dataKey="value" radius={4}>
            {data.map((d) => <Cell key={d.label} fill={COLORS[d.tone]} />)}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
