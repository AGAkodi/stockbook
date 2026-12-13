import { naira, windowLabel } from "@/lib/format";
import type { GapPeriod } from "@/lib/data";

/** The fixed alert wording from backend/app/reports.py (template_text, gap branch). */
export function alertText(g: GapPeriod): string {
  const plus = Number(g.band) ? ` (give or take ${naira(g.band)})` : "";
  const cats = g.top_categories.join(" and ");
  const where = cats ? ` Most of the stock that moved was ${cats}.` : "";
  return (
    `StockBook check, ${windowLabel(g.period_start, g.period_end)}: about ${naira(Math.abs(Number(g.leakage)))} ` +
    `of stock left the shelves with no matching payment or cash${plus}.${where} Worth a look.`
  );
}
