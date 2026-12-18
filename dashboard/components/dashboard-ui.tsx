import Link from "next/link";
import { ArrowRight, Banknote, Camera, FileText, Truck } from "lucide-react";

import type { StockRow, TimelineEntry } from "@/lib/data";
import { dayLabel, qty, timeLabel } from "@/lib/format";

export const LOW_DAYS = 3;

export function isLow(s: StockRow): boolean {
  return s.days_left !== null && Number(s.days_left) <= LOW_DAYS;
}

export function PageHeader({
  shopName, title, note, children,
}: { shopName: string; title: string; note?: React.ReactNode; children?: React.ReactNode }) {
  return (
    <header className="flex flex-wrap items-end justify-between gap-4 pb-8 pt-8 lg:pt-10">
      <div>
        <p className="text-[13px] text-text-3">{shopName}</p>
        <h1 className="mt-1 text-[28px] font-medium leading-[1.15] tracking-[-0.01em] sm:text-[32px]">{title}</h1>
        {note && <p className="mt-2 max-w-[60ch] text-[14px] leading-relaxed text-text-2">{note}</p>}
      </div>
      {children}
    </header>
  );
}

export function Panel({ children, flush }: { children: React.ReactNode; flush?: boolean }) {
  return (
    <div className={`rounded-[16px] border border-black/5 bg-white shadow-[0_1px_2px_rgba(15,37,71,0.04)] ${flush ? "" : "p-5"}`}>
      {children}
    </div>
  );
}

export function PanelHead({ title, aside, href }: { title: string; aside?: string; href?: string }) {
  return (
    <div className="flex items-baseline justify-between gap-3 px-5 pb-3 pt-5">
      <h2 className="text-[15px] font-medium">{title}</h2>
      {href ? (
        <Link href={href} className="inline-flex items-center gap-1 text-[13px] text-blue-deep hover:underline">
          {aside ?? "See all"} <ArrowRight className="size-3.5" strokeWidth={1.5} />
        </Link>
      ) : (
        aside && <p className="text-[13px] text-text-3">{aside}</p>
      )}
    </div>
  );
}

export function Stat({
  label, sub, children, tone,
}: { label: string; sub: string; children: React.ReactNode; tone?: "orange" | "blue" }) {
  const filled = tone === "orange" ? "grad-orange text-white shadow-[0_10px_24px_rgba(234,88,12,0.22)]" : tone === "blue" ? "grad-blue text-white" : "border border-black/6 bg-white";
  return (
    <div className={`flex min-h-[132px] flex-col justify-between rounded-[14px] p-5 ${filled}`}>
      <p className={`text-[13px] ${tone ? "text-white/85" : "text-text-2"}`}>{label}</p>
      <div>
        <p className="font-mono text-[22px] font-medium leading-none tabular-nums sm:text-[30px]">
          {children}
        </p>
        <p className={`mt-3 text-[12px] leading-4 ${tone ? "text-white/80" : "text-text-3"}`}>{sub}</p>
      </div>
    </div>
  );
}

/** Shown where a new shop has nothing yet: what to send in the chat to fill it. */
export function Empty({ children }: { children: React.ReactNode }) {
  return <p className="px-5 py-6 text-[14px] leading-relaxed text-text-3">{children}</p>;
}

export function StockTable({ rows }: { rows: StockRow[] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-[14px]">
        <thead>
          <tr className="border-y border-black/6 text-left text-[12px] text-text-3">
            <th className="px-5 py-2 font-normal">Item</th>
            <th className="px-3 py-2 text-right font-normal">In stock</th>
            <th className="px-3 py-2 text-right font-normal">Days left</th>
            <th className="hidden px-5 py-2 text-right font-normal sm:table-cell">Last count</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((s) => (
            <tr key={s.name} className="h-11 border-b border-black/5 last:border-0">
              <td className="max-w-[11rem] truncate px-5 sm:max-w-none">{s.name}</td>
              <td className="px-3 text-right font-mono tabular-nums">{s.stock === null ? "–" : qty(s.stock)}</td>
              <td className="px-3 text-right font-mono tabular-nums">
                {s.days_left === null ? (
                  <span className="text-text-3">–</span>
                ) : isLow(s) ? (
                  <span className="inline-flex items-center gap-1.5 text-gap">
                    <span aria-hidden className="size-1.5 rounded-full bg-gap" />
                    {qty(s.days_left)}
                  </span>
                ) : (
                  qty(s.days_left)
                )}
              </td>
              <td className="hidden px-5 text-right text-[13px] text-text-3 sm:table-cell">
                {s.last_count ? `${dayLabel(s.last_count)}, ${timeLabel(s.last_count)}` : "–"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const KIND = {
  restock: { icon: Truck, label: "Restock" },
  count: { icon: Camera, label: "Count" },
  cash: { icon: Banknote, label: "Cash" },
  statement: { icon: FileText, label: "Money in" },
} as const;

export function LedgerRow({ t, timeOnly = false }: { t: TimelineEntry; timeOnly?: boolean }) {
  const k = KIND[t.kind];
  return (
    <li className="flex gap-3 border-b border-black/5 py-3 last:border-0">
      <span className="mt-0.5 grid size-7 shrink-0 place-items-center rounded-full bg-sky-2">
        <k.icon className="size-4 text-blue" strokeWidth={1.5} aria-label={k.label} />
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex items-baseline justify-between gap-3">
          <p className="truncate text-[14px]">
            {t.title}
            {t.pending && <span className="ml-1.5 text-[12px] text-orange-deep">not confirmed</span>}
          </p>
          <time className="shrink-0 font-mono text-[12px] tabular-nums text-text-3">
            {timeOnly ? timeLabel(t.ts) : `${dayLabel(t.ts).split(" ").slice(0, 2).join(" ")}, ${timeLabel(t.ts)}`}
          </time>
        </div>
        <p className="truncate text-[13px] text-text-2">{t.detail}</p>
      </div>
    </li>
  );
}
