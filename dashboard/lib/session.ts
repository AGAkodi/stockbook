import "server-only";

import { cookies, headers } from "next/headers";
import { redirect } from "next/navigation";

import { COOKIE, readSession, type Session } from "@/lib/auth";

export async function getSession(): Promise<Session | null> {
  return readSession((await cookies()).get(COOKIE)?.value);
}

export async function requireSession(): Promise<Session> {
  const s = await getSession();
  if (!s) redirect("/login");
  return s;
}

/** The visitor's IP, as the host's proxy reports it. Used only for rate limits. */
export async function clientIp(): Promise<string> {
  const h = await headers();
  return (h.get("x-forwarded-for")?.split(",")[0] ?? h.get("x-real-ip") ?? "local").trim();
}
