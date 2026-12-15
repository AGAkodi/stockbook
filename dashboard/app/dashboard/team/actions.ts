"use server";

import { cookies } from "next/headers";
import { revalidatePath } from "next/cache";

import { COOKIE } from "@/lib/auth";
import { backend } from "@/lib/backend";
import { requireSession } from "@/lib/session";

export type TeamState = { error?: string; added?: string; values?: { name: string; phone: string }; n?: number };

const DEMO = "The demo login is view only. Set up your own shop to add people";

export async function addMember(prev: TeamState, form: FormData): Promise<TeamState> {
  const session = await requireSession();
  const name = String(form.get("name") ?? "").trim();
  const phone = String(form.get("phone") ?? "").trim();
  const n = (prev.n ?? 0) + 1;
  // Errors send back what was typed, so the form doesn't come back empty.
  const fail = (error: string): TeamState => ({ error, values: { name, phone }, n });
  if (session.role !== "owner") return fail(DEMO);
  const token = (await cookies()).get(COOKIE)?.value;
  const r = await backend<{ member: { name: string } }>("/team", { body: { name, phone }, token });
  if (r.status === 401) return fail("Your sign-in has ended. Sign in again");
  if (!r.ok) return fail((r.data.message ?? "Couldn't add them. Try again").replace(/\.$/, ""));
  revalidatePath("/dashboard/team");
  return { added: r.data.member.name, n };
}

export async function removeMember(form: FormData): Promise<void> {
  const session = await requireSession();
  if (session.role !== "owner") return;
  const id = String(form.get("id") ?? "");
  if (!/^[0-9a-f-]{36}$/i.test(id)) return;
  const token = (await cookies()).get(COOKIE)?.value;
  await backend(`/team/${id}`, { method: "DELETE", token });
  revalidatePath("/dashboard/team");
}
