"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { backend } from "@/lib/backend";

type Values = { shop_name: string; owner_name: string; phone: string; staff: { name: string; phone: string }[] };
export type SignupState = { error?: string; values?: Values; n?: number };

export async function signup(prev: SignupState, form: FormData): Promise<SignupState> {
  const names = form.getAll("staff_name").map(String);
  const phones = form.getAll("staff_phone").map(String);
  const staff = names
    .map((name, i) => ({ name: name.trim(), phone: (phones[i] ?? "").trim() }))
    .filter((p) => p.name || p.phone);
  const body = {
    shop_name: String(form.get("shop_name") ?? "").trim(),
    owner_name: String(form.get("owner_name") ?? "").trim(),
    phone: String(form.get("phone") ?? "").trim(),
    staff,
  };
  // Send back what was typed, so a mistake doesn't wipe the form.
  const fail = (error: string): SignupState => ({ error, values: body, n: (prev.n ?? 0) + 1 });
  if (staff.some((p) => !p.name || !p.phone)) {
    return fail("Each staff member needs both a name and a phone number");
  }
  const r = await backend<{ shop_name: string }>("/signup", { body });
  if (r.status === 429) return fail("Too many sign-ups from here. Try again in an hour");
  if (!r.ok) return fail((r.data.message ?? "Something went wrong. Try again").replace(/\.$/, ""));
  (await cookies()).set("sb_new_shop", r.data.shop_name, {
    httpOnly: true, sameSite: "lax", maxAge: 60 * 30, path: "/signup",
  });
  redirect("/signup/done");
}
