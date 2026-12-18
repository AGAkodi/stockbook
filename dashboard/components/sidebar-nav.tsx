"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { LayoutGrid, Package, ScrollText, Users } from "lucide-react";

const NAV = [
  { href: "/dashboard", label: "Overview", icon: LayoutGrid },
  { href: "/dashboard/stock", label: "Stock", icon: Package },
  { href: "/dashboard/ledger", label: "Ledger", icon: ScrollText },
  { href: "/dashboard/team", label: "Team", icon: Users },
];

function isActive(path: string, href: string) {
  return href === "/dashboard" ? path === href : path === href || path.startsWith(`${href}/`);
}

/** Desktop: a vertical list. Small screens: a row of tabs under the top bar. */
export function SidebarNav({ compact = false }: { compact?: boolean }) {
  const path = usePathname();
  if (compact) {
    return (
      <nav className="flex gap-1 overflow-x-auto border-b border-black/6 bg-white px-3 lg:hidden">
        {NAV.map((n) => {
          const on = isActive(path, n.href);
          return (
            <Link
              key={n.href} href={n.href} aria-current={on ? "page" : undefined}
              className={`flex h-11 shrink-0 items-center border-b-2 px-3 text-[14px] transition-colors ${
                on ? "border-blue font-medium text-blue-deep" : "border-transparent text-text-2 hover:text-text-1"
              }`}
            >
              {n.label}
            </Link>
          );
        })}
      </nav>
    );
  }
  return (
    <nav className="space-y-0.5">
      {NAV.map((n) => {
        const on = isActive(path, n.href);
        return (
          <Link
            key={n.href} href={n.href} aria-current={on ? "page" : undefined}
            className={`flex h-9 items-center gap-2.5 rounded-[8px] px-2 text-[14px] transition-colors ${
              on ? "bg-palm-soft font-medium text-blue-deep" : "text-text-2 hover:bg-graphite-raised hover:text-text-1"
            }`}
          >
            <n.icon className={`size-4 ${on ? "text-blue" : "text-text-3"}`} strokeWidth={1.5} />
            {n.label}
          </Link>
        );
      })}
    </nav>
  );
}
