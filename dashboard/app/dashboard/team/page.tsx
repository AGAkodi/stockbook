import { redirect } from "next/navigation";

import { Sidebar } from "@/components/sidebar";
import { chatLink } from "@/lib/backend";
import { getShopById, getTeam } from "@/lib/data";
import { requireSession } from "@/lib/session";

import { removeMember } from "./actions";
import { AddMemberForm } from "./add-form";

export const dynamic = "force-dynamic";

export default async function TeamPage() {
  const session = await requireSession();
  const shop = await getShopById(session.shop);
  if (!shop) redirect("/login");
  const [team, link] = await Promise.all([getTeam(shop.id), chatLink()]);
  const demo = session.role === "demo";

  return (
    <div className="min-h-dvh bg-graphite-bg bg-[linear-gradient(180deg,#d3e6fb_0px,#e9f2fd_220px,#f4f8fd_420px)] bg-no-repeat text-text-1 lg:grid lg:grid-cols-[248px_minmax(0,1fr)]">
      <Sidebar shopName={shop.name} demo={demo} active="team" />

      <main className="mx-auto w-full max-w-[960px] px-5 pb-16 sm:px-8">
        <header className="pb-8 pt-8 lg:pt-10">
          <p className="text-[13px] text-text-3">{shop.name}</p>
          <h1 className="mt-1 text-[28px] font-medium leading-[1.15] tracking-[-0.01em] sm:text-[32px]">Team</h1>
          <p className="mt-2 max-w-[56ch] text-[14px] leading-relaxed text-text-2">
            People on this list can send StockBook shelf photos, restocks and cash counts. Each person links
            once by opening StockBook{link && <> on <a href={link} target="_blank" rel="noreferrer" className="text-blue-deep underline underline-offset-2">Telegram</a></>} and
            tapping Share my phone number.
          </p>
        </header>

        <section className="rounded-[16px] border border-black/5 bg-white p-5 shadow-[0_1px_2px_rgba(15,37,71,0.04)]">
          <h2 className="text-[15px] font-medium">Add someone</h2>
          <p className="mb-4 mt-1 text-[13px] text-text-3">
            {demo ? "The demo login is view only. Set up your own shop to add people" : "You can also send \"add Musa 0803 123 4567\" to StockBook in chat"}
          </p>
          <AddMemberForm disabled={demo} />
        </section>

        <section className="mt-4 overflow-hidden rounded-[16px] border border-black/5 bg-white shadow-[0_1px_2px_rgba(15,37,71,0.04)]">
          <div className="flex items-baseline justify-between px-5 pb-3 pt-5">
            <h2 className="text-[15px] font-medium">People</h2>
            <span className="font-mono text-[12px] text-text-3">{team.length}</span>
          </div>
          <ul className="divide-y divide-black/5">
            {team.map((m) => (
              <li key={m.id} className="flex items-center gap-3 px-5 py-3">
                <span className={`grid size-9 shrink-0 place-items-center rounded-full text-[13px] font-medium ${m.role === "owner" ? "grad-orange text-white" : "bg-sky-2 text-blue-deep"}`}>
                  {(m.name ?? "?").split(/\s+/).map((w) => w[0]).slice(0, 2).join("").toUpperCase()}
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-[14px] font-medium">
                    {m.name ?? "No name"}
                    {m.role === "owner" && <span className="ml-2 text-[12px] font-normal text-text-3">Owner</span>}
                  </p>
                  <p className="font-mono text-[12px] text-text-3">{m.phone}</p>
                </div>
                <span className={`hidden items-center gap-1.5 text-[12px] sm:flex ${m.linked ? "text-text-2" : "text-orange-deep"}`}>
                  <span aria-hidden className={`size-1.5 rounded-full ${m.linked ? "bg-blue" : "bg-orange"}`} />
                  {m.linked ? "Linked" : "Not linked yet"}
                </span>
                {m.role !== "owner" && !demo && (
                  <form action={removeMember}>
                    <input type="hidden" name="id" value={m.id} />
                    <button
                      aria-label={`Remove ${m.name ?? "this person"}`}
                      className="h-8 rounded-full px-3 text-[13px] text-text-2 transition-colors hover:bg-gap-soft hover:text-orange-deep"
                    >
                      Remove
                    </button>
                  </form>
                )}
              </li>
            ))}
          </ul>
        </section>
      </main>
    </div>
  );
}
