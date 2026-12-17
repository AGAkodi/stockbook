import Image from "next/image";
import Link from "next/link";
import { ArrowUpRight, Mic, Camera, FileText } from "lucide-react";

import { Hero } from "@/components/landing-hero";
import { alertText } from "@/lib/alert";
import {
  getBiggestGap, getGapCategories, getHeadline, getShop, getStock, getTimeline,
} from "@/lib/data";
import { naira, qty } from "@/lib/format";
import { chatLink } from "@/lib/backend";

export const dynamic = "force-dynamic";

// Free Unsplash photos (unsplash.com/license), served from Unsplash's CDN.
const PHOTO = (id: string, w: number) => `https://images.unsplash.com/${id}?w=${w}&q=75&auto=format`;
const SHOPKEEPER = "photo-1761370571806-886404629697"; // man in a provisions shop
const DRINKS = "photo-1682989356919-cf820b8560c7"; // shelf of bottled drinks
const TRADER = "photo-1575303093127-18b3c4ef8c41"; // trader at a tomato stall
const KIOSK = "photo-1678636148871-f23df4fabbe5"; // kiosk shelf with bottles

async function load() {
  try {
    const shop = await getShop();
    if (!shop) return null;
    const [headline, gap, stock, categories, timeline] = await Promise.all([
      getHeadline(shop.id), getBiggestGap(shop.id), getStock(shop.id),
      getGapCategories(shop.id), getTimeline(shop.id, 6),
    ]);
    const low = stock.filter((s) => s.days_left !== null && Number(s.days_left) <= 3).slice(0, 3);
    return { shop, headline, gap, low, categories, timeline };
  } catch {
    return null;
  }
}

export default async function Landing() {
  const data = await load();
  const hero = data && {
    shopName: data.shop.name, headline: data.headline, gap: data.gap, low: data.low,
    categories: data.categories, timeline: data.timeline,
  };
  return (
    <div className="bg-paper text-ink">
      <Hero data={hero} />
      <Statement data={data} />
      <HowItWorks />
      <Week data={data} />
      <Ask data={data} />
      <Principles />
      <Footer />
    </div>
  );
}

type Data = Awaited<ReturnType<typeof load>>;

const weekday = (d: string) =>
  new Date(d).toLocaleDateString("en-GB", { weekday: "short", timeZone: "Africa/Lagos" });

function Statement({ data }: { data: Data }) {
  return (
    <section className="mx-auto max-w-[1440px] px-6 py-24 sm:px-8 sm:py-32">
      <div className="flex flex-wrap items-center justify-center gap-3 text-[13px] text-ink-2">
        <span className="rounded-full border border-ink/10 bg-paper-card px-3 py-1">
          {data?.shop.name ?? "Mama Ngozi Provisions, Minna"}
        </span>
        <span className="rounded-full border border-ink/10 bg-paper-card px-3 py-1">English and Pidgin</span>
      </div>

      <h2 className="mx-auto mt-10 max-w-[56rem] text-[clamp(40px,6.4vw,84px)] font-normal leading-[1.02] tracking-[-0.035em]">
        <span className="block sm:pl-[8%]">StockBook means</span>
        <span className="block text-right sm:pr-[4%]">knowing where it went</span>
      </h2>

      {data?.gap ? (
        <div className="mx-auto mt-16 max-w-[34rem]">
          <p className="mb-3 text-center text-[13px] text-ink-3">The alert the owner gets, from this week at the demo shop</p>
          <div className="rounded-[16px] border border-ink/8 bg-paper-card p-2 shadow-[0_8px_24px_rgba(31,27,22,0.06)]">
            <div className="flex items-center gap-3 rounded-[10px] bg-paper-raised px-4 py-3">
              <span className="grad-blue grid size-8 place-items-center rounded-full text-[13px] font-medium text-white">₦</span>
              <div className="leading-tight">
                <p className="text-[14px] font-medium">StockBook</p>
                <p className="text-[12px] text-ink-3">to the shop owner</p>
              </div>
            </div>
            <p className="px-4 pb-4 pt-4 text-[15px] leading-[24px] text-ink">{alertText(data.gap)}</p>
            <div className="flex items-end justify-between border-t border-ink/8 px-4 pb-2 pt-3">
              <span className="text-[12px] text-ink-3">Gap this week</span>
              <span className="ledger-total font-mono text-[22px] font-medium tabular-nums text-orange-deep">
                {naira(data.headline.gap)}
              </span>
            </div>
          </div>
        </div>
      ) : null}
    </section>
  );
}

function SectionTag({ n, children }: { n: string; children: React.ReactNode }) {
  return (
    <span className="inline-flex items-center gap-2 rounded-full border border-ink/10 bg-paper-card px-3 py-1 text-[12px] text-ink-2">
      <span className="font-mono text-orange-deep">{n}</span>
      {children}
    </span>
  );
}

function HowItWorks() {
  const cards = [
    { id: SHOPKEEPER, icon: Camera, title: "Shelf count", body: "A photo at closing, read item by item", tall: true },
    { id: KIOSK, icon: Mic, title: "Restock", body: "A voice note when goods arrive, confirmed with 1", tall: false },
    { id: TRADER, icon: FileText, title: "Money in", body: "The POS or bank statement you already get", tall: false },
  ];
  return (
    <section id="how" className="mx-auto max-w-[1440px] scroll-mt-8 px-6 pb-24 sm:px-8 sm:pb-32">
      <div className="grid items-center gap-12 lg:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
        <div>
          <SectionTag n="01">How it works</SectionTag>
          <h3 className="mt-6 text-[36px] font-normal leading-[1.1] tracking-[-0.02em] sm:text-[44px]">
            No new till.
            <br />
            No new habit
          </h3>
          <p className="mt-5 max-w-[26rem] text-[16px] leading-[26px] text-ink-2">
            Staff keep selling the way they do. StockBook compares what left the shelf with the
            money that came in, card, transfer and cash, and tells the owner when they don&apos;t match.
          </p>
          <Link
            href="/dashboard"
            className="mt-8 inline-flex h-11 items-center gap-2 grad-blue rounded-full px-6 text-[15px] font-medium text-white shadow-[0_6px_16px_rgba(29,78,216,0.25)] transition-opacity hover:opacity-90"
          >
            Open the dashboard
          </Link>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3 sm:items-start">
          {cards.map((c, i) => (
            <figure key={c.title} className={i === 1 ? "sm:mt-24" : i === 2 ? "sm:mt-8" : ""}>
              <div className={`relative overflow-hidden rounded-[16px] bg-paper-raised ${c.tall ? "aspect-[16/11] sm:aspect-[4/5]" : "aspect-[16/11] sm:aspect-[3/4]"}`}>
                <Image src={PHOTO(c.id, 900)} alt="" fill sizes="(min-width: 1024px) 22vw, (min-width: 640px) 33vw, 100vw" className="object-cover" />
                <span className="absolute bottom-3 left-3 inline-flex items-center gap-2 rounded-full bg-white/85 px-3 text-ink backdrop-blur-sm py-1.5 text-[13px]">
                  <c.icon className="size-4" strokeWidth={1.5} /> {c.title}
                </span>
              </div>
              <figcaption className="mt-3 text-[14px] leading-5 text-ink-2">{c.body}</figcaption>
            </figure>
          ))}
        </div>
      </div>
    </section>
  );
}

function Week({ data }: { data: Data }) {
  const h = data?.headline;
  const gap = data?.gap;
  const low = data?.low ?? [];
  const cards = [
    {
      id: DRINKS,
      title: "The gap",
      sub: gap ? `${gap.top_categories.join(" and ") || "stock"}` : "No gap this week",
      chip: gap ? naira(Math.abs(Number(gap.leakage))) : naira(0),
      chipTone: gap ? "gap" : "ok",
      meta: [
        ["Window", gap ? `${weekday(gap.period_start)} to ${weekday(gap.period_end)}` : "None"],
        ["Give or take", h ? naira(h.band) : "–"],
        ["Staff named", "Never"],
      ],
    },
    {
      id: KIOSK,
      title: "Running low",
      sub: low.length ? `${low.length} item${low.length === 1 ? "" : "s"} under 3 days` : "Nothing under 3 days",
      chip: low[0] ? `${qty(low[0].stock ?? 0)} left` : "Stocked",
      chipTone: low[0] ? "warn" : "ok",
      meta: low.slice(0, 3).map((s) => [s.name.split(" ").slice(0, 2).join(" "), `${qty(s.days_left ?? 0)} days`]),
    },
    {
      id: SHOPKEEPER,
      title: "Money in",
      sub: "Card, transfer and cash",
      chip: h ? naira(h.recorded) : "–",
      chipTone: "neutral",
      meta: [
        ["Expected", h ? naira(h.expected) : "–"],
        ["Checks", h ? String(h.periods) : "–"],
        ["Cash missed", h ? `${h.missing_cash_days} days` : "–"],
      ],
    },
  ];
  const tone: Record<string, string> = {
    gap: "grad-orange text-white", warn: "bg-gap-soft text-orange-deep", ok: "bg-palm-soft text-palm", neutral: "bg-palm-soft text-blue-deep",
  };
  return (
    <section id="week" className="mx-auto max-w-[1440px] scroll-mt-8 px-6 pb-24 sm:px-8 sm:pb-32">
      <SectionTag n="02">This week at the demo shop</SectionTag>
      <div className="mt-6 flex flex-col justify-between gap-6 md:flex-row md:items-end">
        <h3 className="text-[clamp(44px,7vw,88px)] font-normal leading-[0.98] tracking-[-0.04em]">Read the week</h3>
        <p className="max-w-[22rem] text-[15px] leading-6 text-ink-2">
          Seven days of shelf counts, restocks, cash counts and POS payments, reconciled every evening.
        </p>
      </div>

      {/* Docked summary row, standing in for the reference's search bar. */}
      <div className="mt-10 grid grid-cols-2 gap-px overflow-hidden rounded-[14px] border border-ink/8 bg-ink/8 md:grid-cols-[repeat(4,1fr)_auto]">
        {[
          ["Shop", data?.shop.name ?? "–"],
          ["Period", "Last 7 days"],
          ["Expected sales", h ? naira(h.expected) : "–"],
          ["Money recorded", h ? naira(h.recorded) : "–"],
        ].map(([k, v]) => (
          <div key={k} className="bg-paper-card px-5 py-4">
            <p className="text-[13px] font-medium">{k}</p>
            <p className="mt-1 truncate font-mono text-[13px] tabular-nums text-ink-2">{v}</p>
          </div>
        ))}
        <div className="col-span-2 flex items-center bg-paper-card px-4 py-3 md:col-span-1">
          <Link href="/dashboard" className="inline-flex h-10 w-full items-center justify-center grad-blue rounded-full px-5 text-[14px] font-medium text-white transition-opacity hover:opacity-90">
            Open
          </Link>
        </div>
      </div>

      <div className="mt-4 grid gap-4 md:grid-cols-3">
        {cards.map((c) => (
          <article key={c.title} className="rounded-[16px] border border-ink/8 bg-paper-card p-2">
            <div className="flex items-start justify-between gap-3 px-3 pb-3 pt-2">
              <div>
                <p className="text-[15px] font-medium">{c.title}</p>
                <p className="text-[13px] text-ink-3">{c.sub}</p>
              </div>
              <span className={`shrink-0 rounded-[6px] px-2 py-1 font-mono text-[12px] tabular-nums ${tone[c.chipTone]}`}>
                {c.chip}
              </span>
            </div>
            <div className="relative aspect-[16/10] overflow-hidden rounded-[10px] bg-paper-raised">
              <Image src={PHOTO(c.id, 900)} alt="" fill sizes="(min-width: 768px) 33vw, 100vw" className="object-cover" />
            </div>
            <dl className="grid grid-cols-3 gap-3 px-3 pb-2 pt-4">
              {c.meta.map(([k, v]) => (
                <div key={k} className="min-w-0">
                  <dt className="text-[12px] leading-4 text-ink-3">{k}</dt>
                  <dd className="mt-1 text-[13px] font-medium leading-5 tabular-nums">{v}</dd>
                </div>
              ))}
            </dl>
          </article>
        ))}
      </div>
    </section>
  );
}

function Ask({ data }: { data: Data }) {
  const low = data?.low ?? [];
  const answer = low.length
    ? `Running low: ${low.map((s) => `${s.name} (${qty(s.stock ?? 0)} left, about ${qty(s.days_left ?? 0)} days)`).join(", ")}.`
    : "Nothing is under 3 days of stock right now.";
  return (
    <section id="ask" className="scroll-mt-8 border-y border-ink/8 bg-paper-card">
      <div className="mx-auto grid max-w-[1440px] items-center gap-12 px-6 py-24 sm:px-8 lg:grid-cols-2">
        <div>
          <SectionTag n="03">Ask StockBook</SectionTag>
          <h3 className="mt-6 text-[36px] font-normal leading-[1.1] tracking-[-0.02em] sm:text-[44px]">
            Ask the way you talk
          </h3>
          <p className="mt-5 max-w-[28rem] text-[16px] leading-[26px] text-ink-2">
            Owners ask in English or Pidgin. Every figure in the reply is read from the shop&apos;s
            records. The model only writes the sentence around it, and a check throws the answer
            away if it adds a number of its own.
          </p>
        </div>
        <div className="mx-auto w-full max-w-[30rem] space-y-3">
          <div className="ml-auto w-fit max-w-[80%] grad-blue rounded-[14px] rounded-br-[4px] px-4 py-3 text-[15px] text-white">
            Wetin dey finish?
          </div>
          <div className="w-fit max-w-[92%] rounded-[14px] rounded-bl-[4px] border border-ink/8 bg-paper px-4 py-3 text-[15px] leading-6">
            {answer}
          </div>
          <p className="pt-1 text-[12px] text-ink-3">Figures from the demo shop, as of the last shelf count</p>
        </div>
      </div>
    </section>
  );
}

function Principles() {
  const items = [
    ["Numbers from the records", "Leakage, totals and stock are worked out in code from the shop's data. Never by the model."],
    ["Never names staff", "Alerts describe a time window and a category. They don't say or imply who took anything."],
    ["Nothing counts until confirmed", "A restock read from a voice note or receipt waits for a person to reply 1."],
  ];
  return (
    <section id="rules" className="mx-auto max-w-[1440px] scroll-mt-8 px-6 py-24 sm:px-8 sm:py-32">
      <div className="grid gap-10 md:grid-cols-3">
        {items.map(([t, b]) => (
          <div key={t} className="border-t border-ink/12 pt-6">
            <p className="text-[18px] font-medium">{t}</p>
            <p className="mt-2 text-[15px] leading-6 text-ink-2">{b}</p>
          </div>
        ))}
      </div>
      <div className="mt-24 flex flex-col items-start justify-between gap-8 rounded-[24px] bg-[linear-gradient(135deg,#1d4ed8_0%,#2563eb_55%,#3b82f6_100%)] px-8 py-12 text-white sm:flex-row sm:items-center sm:px-12">
        <p className="max-w-[34rem] text-[28px] leading-[1.15] tracking-[-0.02em] sm:text-[36px]">
          See a week at Mama Ngozi&apos;s shop, gap and all
        </p>
        <div className="flex flex-wrap items-center gap-3">
          <Link
            href="/signup"
            className="inline-flex h-12 items-center gap-2 rounded-full bg-white px-6 text-[15px] font-medium text-ink transition-colors hover:bg-sky-2"
          >
            Set up your shop <ArrowUpRight className="size-4" strokeWidth={1.5} />
          </Link>
          <Link
            href="/login?demo=1"
            className="inline-flex h-12 items-center rounded-full border border-white/40 px-6 text-[15px] font-medium text-white transition-colors hover:bg-white/10"
          >
            See the demo
          </Link>
        </div>
      </div>
    </section>
  );
}

// Free Unsplash photo by Se Tsuchiya (unsplash.com/photos/SVVKbAy5CDc): green hill under a blue sky.
const HILL = "photo-1628953535333-a64a918181c0";

async function Footer() {
  const chat = await chatLink().catch(() => "");
  const columns: [string, [string, string][]][] = [
    ["Product", [["How it works", "#how"], ["This week", "#week"], ["Ask StockBook", "#ask"], ["Our rules", "#rules"]]],
    ["Get started", [
      ["Set up your shop", "/signup"], ["Owner sign in", "/login"], ["See the demo shop", "/login?demo=1"],
      ...(chat ? [["Chat on Telegram", chat] as [string, string]] : []),
    ]],
    ["Credits", [["Photos from Unsplash", "https://unsplash.com"], ["Hill photo by Se Tsuchiya", "https://unsplash.com/photos/SVVKbAy5CDc"]]],
  ];
  return (
    <footer className="relative isolate overflow-hidden bg-paper">
      <div className="relative z-10 mx-auto grid max-w-[1280px] gap-12 px-6 pt-20 sm:px-10 lg:grid-cols-[1fr_auto] lg:gap-24">
        <div className="max-w-[22rem]">
          <Link href="/" className="flex items-center gap-2 text-[20px] font-medium text-ink">
            <span aria-hidden className="grad-blue grid size-8 place-items-center rounded-[9px] text-[15px] font-semibold text-white">₦</span>
            stockbook
          </Link>
          <p className="mt-5 text-[15px] leading-6 text-ink-2">
            Tells a shop owner, in plain words, when stock leaves the shop without the money.
          </p>
        </div>
        <div>
          <div className="grid grid-cols-2 gap-x-12 gap-y-10 sm:grid-cols-3 lg:gap-x-20">
            {columns.map(([title, links]) => (
              <div key={title}>
                <p className="text-[15px] font-medium text-ink">{title}</p>
                <ul className="mt-5 space-y-4 text-[14px] text-ink-3">
                  {links.map(([label, href]) => {
                    const external = href.startsWith("http");
                    return (
                      <li key={label}>
                        <a
                          href={href}
                          {...(external ? { target: "_blank", rel: "noreferrer" } : {})}
                          className="transition-colors hover:text-ink"
                        >
                          {label}
                        </a>
                      </li>
                    );
                  })}
                </ul>
              </div>
            ))}
          </div>
          <p className="mt-14 text-[14px] text-ink-2">© {new Date().getFullYear()} StockBook</p>
        </div>
      </div>

      {/* The hill scene: photo, then the wordmark in the sky, then the same photo masked to the
          grass so the hill passes in front of the letters. */}
      <div aria-hidden className="relative -mt-8 aspect-[3/2] w-full sm:aspect-[12/5]">
        <Image src={PHOTO(HILL, 2400)} alt="" fill sizes="100vw" className="object-cover object-[center_40%]" />
        <div className="absolute inset-x-0 top-0 h-[45%] bg-[linear-gradient(180deg,#ffffff_0%,rgba(255,255,255,0.6)_45%,rgba(255,255,255,0)_100%)]" />
        <p className="absolute inset-x-0 top-[29%] text-center text-[18.5vw] font-semibold leading-[0.8] tracking-[-0.055em] text-white sm:top-[32%] sm:text-[19vw]">
          stockbook
        </p>
        <Image
          src={PHOTO(HILL, 2400)} alt="" fill sizes="100vw"
          className="object-cover object-[center_40%] [mask-image:linear-gradient(180deg,transparent_50%,#000_54%)] sm:[mask-image:linear-gradient(180deg,transparent_58%,#000_62%)]"
        />
      </div>
    </footer>
  );
}
