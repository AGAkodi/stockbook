import "server-only";

import { neon } from "@neondatabase/serverless";

import { naira, qty } from "@/lib/format";

// Read-only queries against Neon. Sums and estimates are done in SQL (Postgres), mirroring
// backend/app/ledger.py and reports.py, so the dashboard and the bot show the same numbers.

function db() {
  const url = process.env.DATABASE_URL;
  if (!url) throw new Error("DATABASE_URL is not set");
  return neon(url);
}

export type Shop = { id: string; name: string; demo: boolean };

export async function getShop(): Promise<Shop | null> {
  const sql = db();
  const name = process.env.DASHBOARD_SHOP_NAME ?? null;
  const rows = await sql`
    select s.id, s.name,
      exists (select 1 from stock_events e where e.shop_id = s.id and e.source_ref = 'demo-week')
        as demo
    from shops s
    where ${name}::text is null or s.name = ${name}
    order by s.created_at limit 1`;
  return (rows[0] as Shop) ?? null;
}

/** The signed-in shop. Every dashboard query is limited to this id. */
export async function getShopById(id: string): Promise<Shop | null> {
  if (!/^[0-9a-f-]{36}$/i.test(id)) return null;
  const sql = db();
  const rows = await sql`
    select s.id, s.name,
      exists (select 1 from stock_events e where e.shop_id = s.id and e.source_ref = 'demo-week')
        as demo
    from shops s where s.id = ${id}`;
  return (rows[0] as Shop) ?? null;
}

export type TeamMember = { id: string; name: string | null; phone: string; role: string; linked: boolean };

function maskPhone(p: string): string {
  return p.length < 8 ? p : `+${p.slice(0, 3)} ${p.slice(3, 6)} *** ${p.slice(-4)}`;
}

export async function getTeam(shopId: string): Promise<TeamMember[]> {
  const sql = db();
  const rows = await sql`
    select id, name, phone, coalesce(role, 'staff') as role, telegram_user_id is not null as linked
    from staff where shop_id = ${shopId}
    order by (role = 'owner') desc, name`;
  return (rows as TeamMember[]).map((r) => ({ ...r, phone: maskPhone(r.phone) }));
}

export type Headline = {
  gap: string; band: string; checks: number; periods: number;
  expected: string; recorded: string; missing_cash_days: number;
  latest_gap_start: string | null; latest_gap_end: string | null;
};

export async function getHeadline(shopId: string): Promise<Headline> {
  const sql = db();
  const [h] = await sql`
    with week as (
      select * from reconciliations
      where shop_id = ${shopId} and period_end > now() - interval '7 days'
    )
    select
      coalesce(sum(greatest(leakage, 0)), 0)::text as gap,
      coalesce(sum(band), 0)::text as band,
      (count(*) filter (where status = 'check_data'))::int as checks,
      count(*)::int as periods,
      coalesce(sum(expected_sales), 0)::text as expected,
      coalesce(sum(recorded_money), 0)::text as recorded,
      (select count(*)::int from week w, jsonb_each(w.by_day) d
        where (d.value ->> 'cash_counted')::boolean = false) as missing_cash_days,
      (select period_start from week where status = 'gap' order by leakage desc limit 1)
        as latest_gap_start,
      (select period_end from week where status = 'gap' order by leakage desc limit 1)
        as latest_gap_end
    from week`;
  return h as Headline;
}

export type DayBar = { period_start: string; period_end: string; leakage: string; status: string };

export async function getLeakageByPeriod(shopId: string): Promise<DayBar[]> {
  const sql = db();
  return (await sql`
    select period_start, period_end, leakage::text, status
    from reconciliations
    where shop_id = ${shopId} and period_end > now() - interval '7 days'
    order by period_end`) as DayBar[];
}

export type CategoryBar = { category: string; value: string };

/** Value of stock that left, by category, in periods that showed a gap. */
export async function getGapCategories(shopId: string): Promise<CategoryBar[]> {
  const sql = db();
  return (await sql`
    select c.key as category, sum(c.value::numeric)::text as value
    from reconciliations r, jsonb_each_text(r.by_category) c
    where r.shop_id = ${shopId} and r.status = 'gap'
      and r.period_end > now() - interval '7 days'
    group by c.key
    having sum(c.value::numeric) > 0
    order by sum(c.value::numeric) desc`) as CategoryBar[];
}

export type StockRow = {
  name: string; category: string | null; stock: string | null;
  last_count: string | null; days_left: string | null;
};

/** Last count + confirmed restocks since; days left = stock / average daily units sold. */
export async function getStock(shopId: string): Promise<StockRow[]> {
  const sql = db();
  return (await sql`
    with last_count as (
      select distinct on (item_id) item_id, quantity, ts
      from stock_events
      where shop_id = ${shopId} and type in ('opening', 'count')
      order by item_id, ts desc
    ),
    restocked as (
      select e.item_id, sum(e.quantity) as q
      from stock_events e join last_count lc on lc.item_id = e.item_id
      where e.shop_id = ${shopId} and e.type = 'restock' and e.confirmed and e.ts > lc.ts
      group by e.item_id
    ),
    recent as (
      select * from reconciliations
      where shop_id = ${shopId} and period_end > now() - interval '14 days'
    ),
    sold as (
      select (x ->> 'item_id')::uuid as item_id,
             sum(greatest((x ->> 'units_sold')::numeric, 0)) as units
      from recent r, jsonb_array_elements(r.by_item) x
      group by 1
    ),
    span as (
      select greatest(extract(day from now() - min(period_start)), 1) as days from recent
    )
    select i.name, i.category,
      (lc.quantity + coalesce(r.q, 0))::text as stock,
      lc.ts as last_count,
      case when s.units > 0 then
        round((lc.quantity + coalesce(r.q, 0)) / (s.units / (select days from span)), 1)::text
      end as days_left
    from items i
    left join last_count lc on lc.item_id = i.id
    left join restocked r on r.item_id = i.id
    left join sold s on s.item_id = i.id
    where i.shop_id = ${shopId}
    order by (case when s.units > 0 then
      (lc.quantity + coalesce(r.q, 0)) / (s.units / (select days from span)) end) nulls last,
      i.name`) as StockRow[];
}

export type TimelineEntry = {
  ts: string;
  kind: "restock" | "count" | "cash" | "statement";
  title: string;
  detail: string;
  pending?: boolean;
  demo?: boolean;
};

export async function getTimeline(shopId: string, limit = 40): Promise<TimelineEntry[]> {
  const sql = db();
  const [restocks, counts, cash, statements] = await Promise.all([
    sql`
      select e.ts, i.name, e.quantity::text as quantity, i.unit, i.units_per_pack, e.confirmed,
             e.source, e.source_ref
      from stock_events e join items i on i.id = e.item_id
      where e.shop_id = ${shopId} and e.type = 'restock'
      order by e.ts desc limit ${limit}`,
    sql`
      select max(ts) as ts, min(type) as type, count(*)::int as items,
             bool_or(source_ref = 'demo-week') as demo
      from stock_events
      where shop_id = ${shopId} and type in ('opening', 'count')
      group by source_ref, date_trunc('hour', ts)
      order by max(ts) desc limit ${limit}`,
    sql`
      select ((date + time '20:00') at time zone 'Africa/Lagos') as ts, date::text as date,
             amount::text as amount, source_ref = 'demo-week' as demo
      from cash_counts where shop_id = ${shopId}
      order by date desc limit ${limit}`,
    sql`
      select max(ts) as ts, min(ts) as first_ts, channel, count(*)::int as n,
             coalesce(sum(amount) filter (where direction = 'credit'), 0)::text as credits,
             bool_or(source_ref = 'demo-week') as demo
      from money_events where shop_id = ${shopId}
      group by source_ref, channel, (case when source_ref = 'demo-week' then ts::date end)
      order by max(ts) desc limit ${limit}`,
  ]);
  type Row = Record<string, unknown>;
  const s = (v: unknown) => String(v);
  const entries: TimelineEntry[] = [
    ...(restocks as Row[]).map((r) => {
      const per = Number(r.units_per_pack) || 1;
      const q = Number(r.quantity);
      const packs = r.unit !== "unit" && per > 1 && q % per === 0 ? `${q / per} ${r.unit} ` : "";
      return {
        ts: s(r.ts), kind: "restock" as const, title: `Restock: ${r.name}`,
        detail: `${packs}(${qty(q)} pcs) by ${r.source}`,
        pending: !r.confirmed, demo: r.source_ref === "demo-week",
      };
    }),
    ...(counts as Row[]).map((r) => ({
      ts: s(r.ts), kind: "count" as const,
      title: r.type === "opening" ? "Opening stock count" : "Shelf count",
      detail: `${r.items} items counted`, demo: Boolean(r.demo),
    })),
    ...(cash as Row[]).map((r) => ({
      ts: s(r.ts), kind: "cash" as const, title: "Cash count",
      detail: naira(String(r.amount)), demo: Boolean(r.demo),
    })),
    ...(statements as Row[]).map((r) => ({
      ts: s(r.ts), kind: "statement" as const,
      title: `${String(r.channel ?? "bank").replace(/^./, (c) => c.toUpperCase())} payments`,
      detail: `${r.n} transactions, ${naira(String(r.credits))} in`,
      demo: Boolean(r.demo),
    })),
  ];
  return entries.sort((a, b) => +new Date(b.ts) - +new Date(a.ts)).slice(0, limit);
}

export type GapPeriod = {
  period_start: string; period_end: string; leakage: string; band: string;
  top_categories: string[];
};

/** The biggest gap in the last 7 days, with its top two categories (same rule as reports.py). */
export async function getBiggestGap(shopId: string): Promise<GapPeriod | null> {
  const sql = db();
  const rows = await sql`
    select period_start, period_end, leakage::text, band::text,
      coalesce((
        select array_agg(key order by value::numeric desc)
        from (
          select key, value from jsonb_each_text(r.by_category)
          where value::numeric > 0 order by value::numeric desc limit 2
        ) c
      ), '{}') as top_categories
    from reconciliations r
    where shop_id = ${shopId} and status = 'gap' and period_end > now() - interval '7 days'
    order by leakage desc limit 1`;
  return (rows[0] as GapPeriod) ?? null;
}
