import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from "@/components/ui/table";
import { BarsChart, type ChartBar } from "@/components/charts";
import {
  getGapCategories, getHeadline, getLeakageByPeriod, getShop, getStock, getTimeline,
} from "@/lib/data";
import { dayLabel, naira, qty, timeLabel, windowLabel } from "@/lib/format";

export const dynamic = "force-dynamic";

const LOW_DAYS = 3;
const KIND_LABEL = { restock: "Restock", count: "Count", cash: "Cash", statement: "Money in" };

export default async function Dashboard() {
  const shop = await getShop();
  if (!shop) {
    return <main className="p-6 text-sm">No shop yet. Run the seed script first.</main>;
  }
  const [h, periods, categories, stock, timeline] = await Promise.all([
    getHeadline(shop.id), getLeakageByPeriod(shop.id), getGapCategories(shop.id),
    getStock(shop.id), getTimeline(shop.id),
  ]);

  const byDay: ChartBar[] = periods.map((p) => {
    const v = Number(p.leakage);
    return {
      label: dayLabel(p.period_end).split(" ")[0],
      value: p.status === "check_data" ? Math.abs(v) : Math.max(v, 0),
      display: p.status === "check_data" ? `Data needs checking (${naira(Math.abs(v))})`
        : naira(Math.max(v, 0)),
      tone: p.status === "gap" ? "gap" : p.status === "check_data" ? "check" : "ok",
    };
  });
  const byCategory: ChartBar[] = categories.map((c) => ({
    label: c.category, value: Number(c.value), display: naira(c.value), tone: "gap",
  }));
  const gap = Number(h.gap);

  return (
    <main className="mx-auto max-w-6xl space-y-4 p-4 sm:p-6">
      <header className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-semibold sm:text-2xl">{shop.name}</h1>
          <p className="text-sm text-muted-foreground">StockBook, last 7 days</p>
        </div>
        {shop.demo && <Badge variant="secondary">Demo data</Badge>}
      </header>

      <Card>
        <CardContent className="grid gap-4 pt-6 sm:grid-cols-[1.4fr_1fr]">
          <div>
            <p className="text-sm text-muted-foreground">Stock that left with no matching money</p>
            <p className={`text-4xl font-bold tracking-tight sm:text-5xl ${gap > 0 ? "text-red-600" : "text-green-700"}`}>
              {naira(h.gap)}
            </p>
            <p className="mt-1 text-sm text-muted-foreground">
              give or take {naira(h.band)} · {h.periods} stock check{h.periods === 1 ? "" : "s"}
            </p>
            {h.latest_gap_start && h.latest_gap_end && (
              <p className="mt-3 text-sm">
                Biggest gap: <span className="font-medium">{windowLabel(h.latest_gap_start, h.latest_gap_end)}</span>
              </p>
            )}
          </div>
          <dl className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-1">
            <div><dt className="text-muted-foreground">Expected sales</dt><dd className="font-medium">{naira(h.expected)}</dd></div>
            <div><dt className="text-muted-foreground">Money recorded (sales + cash)</dt><dd className="font-medium">{naira(h.recorded)}</dd></div>
            {h.missing_cash_days > 0 && (
              <div className="col-span-2 text-amber-700 sm:col-span-1">
                {h.missing_cash_days} day{h.missing_cash_days === 1 ? "" : "s"} with no cash count, so the figure is less certain.
              </div>
            )}
            {h.checks > 0 && (
              <div className="col-span-2 text-amber-700 sm:col-span-1">
                {h.checks} check{h.checks === 1 ? "" : "s"} had numbers that need checking.
              </div>
            )}
          </dl>
        </CardContent>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader><CardTitle className="text-base">Gap by day</CardTitle></CardHeader>
          <CardContent><BarsChart data={byDay} /></CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="text-base">What moved in the gap window</CardTitle>
            <p className="text-xs text-muted-foreground">
              Money can&apos;t be tied to one product, so the gap isn&apos;t split by category. This shows the value of stock that left during the gap window, by category.
            </p>
          </CardHeader>
          <CardContent><BarsChart data={byCategory} layout="horizontal" name="Stock value" /></CardContent>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-[1.3fr_1fr]">
        <Card>
          <CardHeader><CardTitle className="text-base">Stock</CardTitle></CardHeader>
          <CardContent className="px-0 sm:px-6">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Item</TableHead>
                  <TableHead className="text-right">In stock</TableHead>
                  <TableHead className="text-right">Days left</TableHead>
                  <TableHead className="hidden text-right sm:table-cell">Last count</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {stock.map((s) => {
                  const low = s.days_left !== null && Number(s.days_left) <= LOW_DAYS;
                  return (
                    <TableRow key={s.name}>
                      <TableCell className="max-w-[10rem] truncate sm:max-w-none">{s.name}</TableCell>
                      <TableCell className="text-right">{s.stock === null ? "–" : qty(s.stock)}</TableCell>
                      <TableCell className="text-right">
                        {s.days_left === null ? "–" : low
                          ? <Badge variant="destructive">{qty(s.days_left)}</Badge>
                          : qty(s.days_left)}
                      </TableCell>
                      <TableCell className="hidden text-right text-muted-foreground sm:table-cell">
                        {s.last_count ? `${dayLabel(s.last_count)} ${timeLabel(s.last_count)}` : "–"}
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle className="text-base">Ledger timeline</CardTitle></CardHeader>
          <CardContent>
            <ol className="max-h-[28rem] space-y-3 overflow-y-auto pr-1">
              {timeline.map((t, i) => (
                <li key={i} className="flex gap-3 text-sm">
                  <Badge variant="outline" className="h-fit w-20 justify-center">{KIND_LABEL[t.kind]}</Badge>
                  <div className="min-w-0">
                    <p className="font-medium">
                      {t.title}
                      {t.pending && <span className="ml-1 text-amber-700">(not confirmed)</span>}
                    </p>
                    <p className="text-muted-foreground">{t.detail}</p>
                    <p className="text-xs text-muted-foreground">{dayLabel(t.ts)} {timeLabel(t.ts)}</p>
                  </div>
                </li>
              ))}
              {!timeline.length && <p className="text-sm text-muted-foreground">Nothing logged yet.</p>}
            </ol>
          </CardContent>
        </Card>
      </div>
    </main>
  );
}
