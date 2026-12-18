"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { COOKIE, PENDING, SESSION_DAYS, checkDemoLogin, makeToken } from "@/lib/auth";
import { backend } from "@/lib/backend";
import { getShop } from "@/lib/data";
import { allow } from "@/lib/limit";
import { clientIp } from "@/lib/session";

const secure = process.env.NODE_ENV === "production";

async function setSession(token: string) {
  (await cookies()).set(COOKIE, token, {
    httpOnly: true, sameSite: "lax", secure, maxAge: 60 * 60 * 24 * SESSION_DAYS, path: "/",
  });
}

export async function requestCode(form: FormData) {
  const phone = String(form.get("phone") ?? "").trim();
  if (phone.replace(/\D/g, "").length < 10) redirect("/login?error=phone");
  const r = await backend("/auth/request-code", { body: { phone } });
  if (r.status === 429) redirect("/login?error=slow");
  if (r.status === 400) redirect("/login?error=phone");
  if (!r.ok) redirect("/login?error=down");
  (await cookies()).set(PENDING, phone, {
    httpOnly: true, sameSite: "lax", secure, maxAge: 60 * 10, path: "/login",
  });
  redirect("/login?sent=1");
}

export async function verifyCode(form: FormData) {
  const jar = await cookies();
  const phone = jar.get(PENDING)?.value;
  if (!phone) redirect("/login?error=expired");
  const code = String(form.get("code") ?? "").replace(/\D/g, "");
  const r = await backend<{ token: string }>("/auth/verify", { body: { phone, code } });
  if (r.status === 429) redirect("/login?error=slow");
  if (!r.ok || !r.data.token) redirect(r.status === 503 ? "/login?error=down" : "/login?error=code");
  jar.delete({ name: PENDING, path: "/login" });
  await setSession(r.data.token);
  redirect("/dashboard");
}

export async function startOver() {
  (await cookies()).delete({ name: PENDING, path: "/login" });
  redirect("/login");
}

export async function demoLogin(form: FormData) {
  // 5 tries per 15 minutes per visitor, so the demo password can't be guessed by brute force.
  if (!allow(`demo:${await clientIp()}`, 5, 15 * 60_000)) redirect("/login?error=demoslow#demo");
  const user = String(form.get("user") ?? "");
  if (!checkDemoLogin(user, String(form.get("password") ?? ""))) redirect("/login?error=demo#demo");
  const shop = await getShop();
  if (!shop) redirect("/login?error=noshop#demo");
  const exp = Math.floor(Date.now() / 1000) + 60 * 60 * 24 * SESSION_DAYS;
  await setSession(await makeToken({ sid: "demo", shop: shop.id, name: shop.name, role: "demo", exp }));
  redirect("/dashboard");
}

export async function signOut() {
  (await cookies()).delete(COOKIE);
  redirect("/");
}

/** For an owner whose number is attached to the demo shop: sign out, then set up a real shop. */
export async function signOutToSignup() {
  (await cookies()).delete(COOKIE);
  redirect("/signup");
}
