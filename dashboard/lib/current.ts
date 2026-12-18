import "server-only";

import { cache } from "react";
import { redirect } from "next/navigation";

import { getShopById, type Shop } from "@/lib/data";
import { requireSession } from "@/lib/session";
import type { Session } from "@/lib/auth";

export type Current = {
  session: Session;
  shop: Shop;
  /** View-only demo login: may look at the seeded demo shop, may not change anything. */
  demoLogin: boolean;
  /**
   * An owner signed in to a shop that holds seeded demo data. Owners only ever see live data,
   * so the dashboard shows a notice instead of the figures.
   */
  blocked: boolean;
};

/** The signed-in session and its shop, read once per request (layout and page share it). */
export const getCurrent = cache(async (): Promise<Current> => {
  const session = await requireSession();
  const shop = await getShopById(session.shop);
  if (!shop) redirect("/login");
  const demoLogin = session.role === "demo";
  return { session, shop, demoLogin, blocked: !demoLogin && shop.demo };
});
