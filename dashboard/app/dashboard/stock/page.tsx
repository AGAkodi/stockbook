import { Empty, LOW_DAYS, LedgerRow, PageHeader, Panel, PanelHead, StockTable, isLow } from "@/components/dashboard-ui";
import { getCurrent } from "@/lib/current";
import { getStock, getTimeline } from "@/lib/data";

export const dynamic = "force-dynamic";

export default async function StockPage() {
  const { shop, blocked } = await getCurrent();
  if (blocked) return null;
  const [stock, timeline] = await Promise.all([getStock(shop.id), getTimeline(shop.id, 100)]);
  const counted = stock.filter((s) => s.stock !== null);
  const low = counted.filter(isLow);
  const waiting = timeline.filter((t) => t.kind === "restock" && t.pending);

  return (
    <>
      <PageHeader
        shopName={shop.name}
        title="Stock"
        note={`What is on the shelf, from the last shelf count plus confirmed restocks. Days left uses this week's pace; ${LOW_DAYS} days or fewer is marked`}
      />

      {waiting.length > 0 && (
        <section className="mb-3">
          <Panel flush>
            <PanelHead title="Restocks waiting for confirmation" aside="They count once someone replies 1 in the chat" />
            <ol className="border-t border-black/6 px-5 py-2">
              {waiting.map((t, i) => <LedgerRow key={i} t={t} />)}
            </ol>
          </Panel>
        </section>
      )}

      <section className="grid gap-3">
        <Panel flush>
          <PanelHead
            title="All items"
            aside={counted.length ? `${counted.length} counted${low.length ? `, ${low.length} running low` : ""}` : undefined}
          />
          {stock.length ? (
            <StockTable rows={stock} />
          ) : (
            <Empty>
              No items yet. Staff send a shelf photo to StockBook at closing, and each item it counts appears here
            </Empty>
          )}
        </Panel>
      </section>
    </>
  );
}
