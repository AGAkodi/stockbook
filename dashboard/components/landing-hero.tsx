import Image from "next/image";
import Link from "next/link";
import {
  ArrowRight, Banknote, Camera, FileText, Home, LayoutGrid, Mic, Package, Plus, ScrollText, Truck,
} from "lucide-react";

import type { CategoryBar, GapPeriod, Headline, StockRow, TimelineEntry } from "@/lib/data";
import { dayLabel, naira, qty, timeLabel } from "@/lib/format";

// Free Unsplash photo (unsplash.com/license): pale blue sky with soft cumulus clouds.
const SKY = "https://images.unsplash.com/photo-1599768793949-2da217e9f093?w=2400&q=75&auto=format";

export type HeroData = {
  shopName: string;
  headline: Headline;
  gap: GapPeriod | null;
  low: StockRow[];
  categories: CategoryBar[];
  timeline: TimelineEntry[];
} | null;

const NAV = [
  ["Home", "#top"],
  ["How it works", "#how"],
  ["This week", "#week"],
  ["Ask", "#ask"],
];

function Nav() {
  return (
    <nav className="relative z-20 mx-auto grid h-20 w-full max-w-[1280px] grid-cols-[1fr_auto] items-center gap-6 px-6 sm:px-10 lg:grid-cols-[1fr_auto_1fr]">
      <Link href="/" className="flex items-center gap-2 text-[18px] font-medium text-ink">
        <span aria-hidden className="grad-blue grid size-7 place-items-center rounded-[8px] text-[14px] font-semibold text-white">₦</span>
        stockbook
      </Link>
      <div className="hidden items-center gap-1 rounded-full border border-white/70 bg-white/45 p-1 text-[14px] text-ink-2 backdrop-blur-md lg:flex">
        {NAV.map(([label, href], i) => (
          <a
            key={label} href={href}
            className={`rounded-full px-4 py-2 transition-colors ${i === 0 ? "bg-white font-medium text-ink shadow-[0_1px_2px_rgba(15,37,71,0.08)]" : "hover:text-ink"}`}
          >
            {label}
          </a>
        ))}
      </div>
      <div className="flex items-center justify-end gap-5 text-[14px]">
        <Link href="/login" className="hidden text-ink-2 transition-colors hover:text-ink sm:inline">Sign in</Link>
        <Link
          href="/signup"
          className="rounded-full bg-white px-5 py-2.5 font-medium text-ink shadow-[0_1px_2px_rgba(15,37,71,0.08)] transition-colors hover:bg-sky-2"
        >
          Set up your shop
        </Link>
      </div>
    </nav>
  );
}

export function Hero({ data }: { data: HeroData }) {
  return (
    <header id="top" className="relative isolate overflow-hidden bg-[linear-gradient(180deg,#bcd9f7_0%,#d6e8fb_45%,#eef5fe_80%,#ffffff_100%)]">
      {/* Sky photo, faded into the page at the bottom so the hero runs into the white section. */}
      <Image
        src={SKY} alt="" fill priority sizes="100vw"
        className="-z-10 object-cover object-bottom opacity-80 [mask-image:linear-gradient(180deg,transparent_0%,#000_35%,#000_70%,transparent_100%)]"
      />
      <div aria-hidden className="pointer-events-none absolute inset-x-0 bottom-0 z-10 h-48 bg-[linear-gradient(180deg,rgba(255,255,255,0)_0%,#ffffff_100%)]" />
      <Nav />

      <div className="relative z-20 mx-auto max-w-[1280px] px-6 sm:px-10">
        <div className="rise-in grid gap-8 pt-10 sm:pt-16 lg:grid-cols-[1fr_22rem] lg:items-start">
          <h1 className="text-[clamp(44px,6.6vw,84px)] font-light leading-[1.02] tracking-[-0.035em] text-ink">
            Take control of
            <br />
            your stock
          </h1>
          <div className="lg:pt-4">
            <p className="text-[16px] leading-[26px] text-ink-2">
              StockBook reads your staff&apos;s shelf photos, voice notes and POS statements on
              WhatsApp, and tells you when stock leaves the shop without the money.
            </p>
            <Link
              href="/login?demo=1"
              className="mt-6 inline-flex h-11 items-center gap-2 rounded-full border border-ink/15 bg-white/50 px-5 text-[15px] font-medium text-ink backdrop-blur-sm transition-colors hover:bg-white"
            >
              See the demo shop <ArrowRight className="size-4" strokeWidth={1.5} />
            </Link>
          </div>
        </div>

        {/* Phone with the owner's screen, floating cards around it. */}
        <div className="relative mx-auto mt-12 h-[660px] max-w-[1100px] sm:mt-4 sm:h-[720px]">
          <Phone data={data} />
          {data && <FloatingCards data={data} />}
        </div>
      </div>
    </header>
  );
}

function Phone({ data }: { data: HeroData }) {
  const actions = [
    { icon: Camera, label: "Shelf" },
    { icon: Mic, label: "Restock" },
    { icon: Banknote, label: "Cash" },
    { icon: FileText, label: "Statement" },
  ];
  const kindIcon = { restock: Truck, count: Camera, cash: Banknote, statement: FileText } as const;
  const recent = (data?.timeline ?? []).slice(0, 3);
  return (
    <div className="absolute left-1/2 top-0 w-[292px] -translate-x-1/2 rotate-[-2deg] sm:w-[312px]">
      <div className="rounded-[46px] bg-[#0b1220] p-[10px] shadow-[0_40px_80px_rgba(15,37,71,0.28),0_8px_20px_rgba(15,37,71,0.18)]">
        <div className="relative overflow-hidden rounded-[36px] bg-[linear-gradient(180deg,#eef5fe_0%,#ffffff_40%)]">
          {/* status bar */}
          <div className="flex h-11 items-center justify-between px-6 pt-1 text-[12px] font-medium text-ink">
            <span>9:41</span>
            <span aria-hidden className="h-[22px] w-[88px] rounded-full bg-[#0b1220]" />
            <span className="font-mono text-[11px]">5G</span>
          </div>

          <div className="px-4 pb-3">
            <div className="flex items-center gap-2.5">
              <span className="grad-orange grid size-9 place-items-center rounded-full text-[13px] font-semibold text-white">MN</span>
              <div className="min-w-0 leading-tight">
                <p className="text-[11px] text-ink-3">Owner</p>
                <p className="truncate text-[14px] font-medium text-ink">{data?.shopName ?? "Mama Ngozi Provisions"}</p>
              </div>
            </div>

            <div className="mt-4 rounded-[18px] border border-ink/6 bg-white p-4 shadow-[0_1px_2px_rgba(15,37,71,0.06)]">
              <p className="text-[11px] text-ink-3">Left with no matching money</p>
              <p className="text-grad-orange mt-1 font-mono text-[30px] font-medium leading-none tabular-nums">
                {data ? naira(data.headline.gap) : "₦0"}
              </p>
              <p className="mt-2 inline-flex rounded-full bg-gap-soft px-2 py-0.5 text-[11px] text-orange-deep">
                {data?.gap ? `${dayLabel(data.gap.period_end).split(" ")[0]} · ${data.gap.top_categories[0] ?? "stock"}` : "This week"}
              </p>
            </div>

            <p className="mt-4 text-[12px] font-medium text-ink">Send to StockBook</p>
            <div className="mt-2 grid grid-cols-4 gap-2">
              {actions.map((a) => (
                <div key={a.label} className="flex flex-col items-center gap-1.5">
                  <span className="grid size-11 place-items-center rounded-full border border-ink/8 bg-white">
                    <a.icon className="size-[18px] text-blue" strokeWidth={1.5} />
                  </span>
                  <span className="text-[10.5px] text-ink-2">{a.label}</span>
                </div>
              ))}
            </div>

            <div className="mt-4 flex items-baseline justify-between">
              <p className="text-[12px] font-medium text-ink">Ledger</p>
              <p className="text-[11px] text-ink-3">Latest</p>
            </div>
            <ul className="mt-1.5 space-y-1.5">
              {recent.map((t, i) => {
                const Icon = kindIcon[t.kind];
                return (
                  <li key={i} className="flex items-center gap-2.5 rounded-[12px] bg-white px-2.5 py-2 shadow-[0_1px_2px_rgba(15,37,71,0.05)]">
                    <span className="grid size-8 place-items-center rounded-full bg-sky-2">
                      <Icon className="size-4 text-blue" strokeWidth={1.5} />
                    </span>
                    <div className="min-w-0 flex-1 leading-tight">
                      <p className="truncate text-[12px] font-medium text-ink">{t.title}</p>
                      <p className="truncate text-[10.5px] text-ink-3">{timeLabel(t.ts)}, {dayLabel(t.ts).split(" ")[0]}</p>
                    </div>
                    <span className="max-w-[78px] truncate text-right font-mono text-[11px] tabular-nums text-ink-2">
                      {t.detail.split(" ")[0]}
                    </span>
                  </li>
                );
              })}
            </ul>
          </div>

          {/* tab bar */}
          <div className="mx-3 mb-3 flex items-center justify-between rounded-full bg-white px-5 py-2 shadow-[0_4px_16px_rgba(15,37,71,0.1)]">
            <Home className="size-[18px] text-blue" strokeWidth={1.5} />
            <Package className="size-[18px] text-ink-3" strokeWidth={1.5} />
            <span className="grad-blue grid size-10 place-items-center rounded-full text-white shadow-[0_6px_14px_rgba(29,78,216,0.35)]">
              <Plus className="size-5" strokeWidth={1.75} />
            </span>
            <ScrollText className="size-[18px] text-ink-3" strokeWidth={1.5} />
            <LayoutGrid className="size-[18px] text-ink-3" strokeWidth={1.5} />
          </div>
        </div>
      </div>
    </div>
  );
}

const DONUT = ["#ea580c", "#2563eb", "#60a5fa", "#bfdbfe"];

function Donut({ categories }: { categories: CategoryBar[] }) {
  const top = categories.slice(0, 3);
  const rest = categories.slice(3).reduce((s, c) => s + Number(c.value), 0);
  const parts = [...top.map((c) => ({ label: c.category, value: Number(c.value) })), ...(rest ? [{ label: "other", value: rest }] : [])];
  const total = parts.reduce((s, p) => s + p.value, 0) || 1;
  const r = 30, C = 2 * Math.PI * r;
  let offset = 0;
  return (
    <div className="flex items-center gap-4">
      <svg viewBox="0 0 80 80" className="size-[84px] -rotate-90" aria-hidden>
        <circle cx="40" cy="40" r={r} fill="none" stroke="#eaf1fb" strokeWidth="12" />
        {parts.map((p, i) => {
          const len = (p.value / total) * C;
          const el = (
            <circle key={p.label} cx="40" cy="40" r={r} fill="none" stroke={DONUT[i]} strokeWidth="12"
              strokeDasharray={`${Math.max(len - 1.5, 0)} ${C}`} strokeDashoffset={-offset} />
          );
          offset += len;
          return el;
        })}
      </svg>
      <ul className="space-y-1.5">
        {parts.map((p, i) => (
          <li key={p.label} className="flex items-center gap-2 text-[11.5px]">
            <span className="size-2 rounded-full" style={{ background: DONUT[i] }} />
            <span className="w-[66px] capitalize text-ink-2">{p.label}</span>
            <span className="font-mono tabular-nums text-ink">{naira(p.value)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function FloatingCards({ data }: { data: NonNullable<HeroData> }) {
  const h = data.headline;
  return (
    <>
      {/* left, upper: money in */}
      <div className="glass absolute left-[2%] top-[60px] hidden w-[230px] rounded-[18px] p-4 md:block lg:left-[6%]">
        <p className="text-[12px] text-ink-3">This week</p>
        <div className="mt-3 space-y-3">
          <div className="flex items-center gap-2.5">
            <span className="h-8 w-1 rounded-full bg-blue" />
            <div className="leading-tight">
              <p className="font-mono text-[17px] font-medium tabular-nums text-ink">{naira(h.recorded)}</p>
              <p className="text-[11px] text-ink-3">money recorded</p>
            </div>
          </div>
          <div className="flex items-center gap-2.5">
            <span className="h-8 w-1 rounded-full bg-orange" />
            <div className="leading-tight">
              <p className="font-mono text-[17px] font-medium tabular-nums text-ink">{naira(h.expected)}</p>
              <p className="text-[11px] text-ink-3">expected from stock sold</p>
            </div>
          </div>
        </div>
      </div>

      {/* left, lower: running low */}
      {data.low.length > 0 && (
        <div className="glass absolute bottom-[90px] left-0 hidden w-[250px] rounded-[18px] p-4 md:block lg:left-[2%]">
          <p className="text-[12px] text-ink-3">Running low</p>
          <ul className="mt-2 space-y-2">
            {data.low.slice(0, 2).map((s) => (
              <li key={s.name} className="flex items-baseline justify-between gap-3">
                <span className="truncate text-[13px] text-ink">{s.name.split(" ").slice(0, 2).join(" ")}</span>
                <span className="shrink-0 font-mono text-[13px] tabular-nums text-orange-deep">
                  {qty(s.days_left ?? 0)} days
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* right: what moved in the gap window */}
      {data.categories.length > 0 && (
        <div className="glass absolute right-0 top-[230px] hidden w-[270px] rounded-[18px] p-4 md:block lg:right-[3%]">
          <p className="mb-3 text-[12px] text-ink-3">What moved in the gap window</p>
          <Donut categories={data.categories} />
        </div>
      )}
    </>
  );
}
