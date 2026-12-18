import Link from "next/link";
import { ExternalLink, LogOut } from "lucide-react";

import { signOut } from "@/app/login/actions";
import { Logo } from "@/components/logo";
import { SidebarNav } from "@/components/sidebar-nav";

export function Sidebar({ shopName, demo }: { shopName: string; demo: boolean }) {
  return (
    <>
      {/* Small screens: one compact bar */}
      <div className="flex h-14 items-center justify-between border-b border-black/6 bg-white px-5 lg:hidden">
        <Wordmark />
        <form action={signOut}>
          <button className="text-[13px] text-text-2 transition-colors hover:text-text-1">Sign out</button>
        </form>
      </div>
      <SidebarNav compact />

      <aside className="sticky top-0 hidden h-dvh flex-col border-r border-black/6 bg-white px-4 py-5 lg:flex">
        <div className="px-2"><Wordmark /></div>

        <div className="mt-8 rounded-[10px] border border-black/6 px-3 py-2.5">
          <p className="truncate text-[13px] font-medium">{shopName}</p>
          <p className="text-[12px] text-text-3">{demo ? "Demo login, view only" : "Owner"}</p>
        </div>

        <p className="mb-2 mt-6 px-2 text-[12px] text-text-3">Shop</p>
        <SidebarNav />

        <div className="mt-auto space-y-0.5">
          <Link href="/" className="flex h-9 items-center gap-2.5 rounded-[8px] px-2 text-[14px] text-text-2 transition-colors hover:bg-graphite-raised hover:text-text-1">
            <ExternalLink className="size-4 text-text-3" strokeWidth={1.5} /> About StockBook
          </Link>
          <form action={signOut}>
            <button className="flex h-9 w-full items-center gap-2.5 rounded-[8px] px-2 text-[14px] text-text-2 transition-colors hover:bg-graphite-raised hover:text-text-1">
              <LogOut className="size-4 text-text-3" strokeWidth={1.5} /> Sign out
            </button>
          </form>
        </div>
      </aside>
    </>
  );
}

export function Wordmark() {
  return (
    <Link href="/" className="flex items-center gap-2 text-[16px] font-medium">
      <Logo markClassName="size-7" />
    </Link>
  );
}
