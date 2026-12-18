import { signOutToSignup } from "@/app/login/actions";
import { Sidebar } from "@/components/sidebar";
import { chatLink } from "@/lib/backend";
import { getCurrent } from "@/lib/current";

export const dynamic = "force-dynamic";

// Every dashboard page shares the sidebar and background. Owners only ever see live data:
// if an owner's number is attached to the seeded demo shop, they get a notice, not its figures.
export default async function DashboardLayout({ children }: { children: React.ReactNode }) {
  const { shop, demoLogin, blocked } = await getCurrent();
  return (
    <div className="min-h-dvh bg-graphite-bg bg-[linear-gradient(180deg,#d3e6fb_0px,#e9f2fd_220px,#f4f8fd_420px)] bg-no-repeat text-text-1 lg:grid lg:grid-cols-[248px_minmax(0,1fr)]">
      <Sidebar shopName={shop.name} demo={demoLogin} />
      <main className="mx-auto w-full max-w-[1440px] px-5 pb-16 sm:px-8">
        {blocked ? <DemoShopNotice shopName={shop.name} /> : children}
      </main>
    </div>
  );
}

async function DemoShopNotice({ shopName }: { shopName: string }) {
  const link = await chatLink();
  return (
    <div className="mx-auto max-w-[560px] pt-16 lg:pt-24">
      <div className="rounded-[16px] border border-black/5 bg-white p-6 shadow-[0_1px_2px_rgba(15,37,71,0.04)]">
        <h1 className="text-[22px] font-medium">This number is attached to the demo shop</h1>
        <p className="mt-3 text-[14px] leading-relaxed text-text-2">
          {shopName} holds sample data for demos, so it isn&apos;t shown to owners. Set up your own shop to see
          your live stock, cash and payments from {link ? <a href={link} target="_blank" rel="noreferrer" className="text-blue-deep underline underline-offset-2">StockBook on Telegram</a> : "StockBook on Telegram"}.
        </p>
        <form action={signOutToSignup}>
          <button className="mt-5 inline-grid h-10 place-items-center rounded-full bg-blue px-5 text-[14px] font-medium text-white transition-colors hover:bg-blue-deep">
            Set up your shop
          </button>
        </form>
      </div>
    </div>
  );
}
