import { Empty, LedgerRow, PageHeader, Panel } from "@/components/dashboard-ui";
import { getCurrent } from "@/lib/current";
import { getTimeline, type TimelineEntry } from "@/lib/data";
import { dayLabel } from "@/lib/format";

export const dynamic = "force-dynamic";

export default async function LedgerPage() {
  const { shop, blocked } = await getCurrent();
  if (blocked) return null;
  const timeline = await getTimeline(shop.id, 200);

  // Group by day, newest first (the query already returns newest first).
  const days: { day: string; rows: TimelineEntry[] }[] = [];
  for (const t of timeline) {
    const day = dayLabel(t.ts);
    if (days.at(-1)?.day === day) days.at(-1)!.rows.push(t);
    else days.push({ day, rows: [t] });
  }

  return (
    <>
      <PageHeader
        shopName={shop.name}
        title="Ledger"
        note="Everything StockBook has logged for this shop: shelf counts, restocks, cash counts and statement payments"
      />
      {days.length ? (
        <div className="grid gap-3">
          {days.map((d) => (
            <Panel flush key={d.day}>
              <h2 className="px-5 pb-2 pt-4 text-[13px] font-medium text-text-2">{d.day}</h2>
              <ol className="border-t border-black/6 px-5 py-1">
                {d.rows.map((t, i) => <LedgerRow key={i} t={t} timeOnly />)}
              </ol>
            </Panel>
          ))}
        </div>
      ) : (
        <Panel flush>
          <Empty>
            Nothing logged yet. Send StockBook a shelf photo, a restock voice note, &quot;cash 25000&quot; or a
            forwarded statement, and it appears here
          </Empty>
        </Panel>
      )}
    </>
  );
}
