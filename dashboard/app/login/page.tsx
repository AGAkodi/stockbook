import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import Link from "next/link";
import { COOKIE, checkLogin, sessionToken } from "@/lib/auth";

async function login(form: FormData) {
  "use server";
  const user = String(form.get("user") ?? "");
  if (!checkLogin(user, String(form.get("password") ?? ""))) redirect("/login?error=1");
  (await cookies()).set(COOKIE, await sessionToken(user), {
    httpOnly: true, sameSite: "lax", secure: process.env.NODE_ENV === "production",
    maxAge: 60 * 60 * 24 * 7, path: "/",
  });
  redirect("/dashboard");
}

export default async function LoginPage({
  searchParams,
}: { searchParams: Promise<{ error?: string }> }) {
  const { error } = await searchParams;
  return (
    <main className="grid min-h-dvh place-items-center bg-paper p-6 text-ink">
      <div className="w-full max-w-[22rem]">
        <Link href="/" className="flex items-center gap-2 text-[17px] font-medium">
          <span aria-hidden className="grid size-6 place-items-center rounded-[6px] bg-ink text-[13px] font-semibold text-white">₦</span>
          StockBook
        </Link>
        <h1 className="mt-10 text-[28px] font-medium leading-tight tracking-[-0.01em]">Owner sign in</h1>
        <p className="mt-2 text-[14px] text-ink-2">The demo login for Mama Ngozi Provisions</p>
        <form action={login} className="mt-8 space-y-3">
          <label className="block">
            <span className="text-[13px] text-ink-2">User</span>
            <input name="user" autoComplete="username" required
              className="mt-1.5 h-11 w-full rounded-[10px] border border-ink/12 bg-paper-card px-3 text-[15px] outline-none transition-colors focus:border-ink/40" />
          </label>
          <label className="block">
            <span className="text-[13px] text-ink-2">Password</span>
            <input name="password" type="password" required autoComplete="current-password"
              className="mt-1.5 h-11 w-full rounded-[10px] border border-ink/12 bg-paper-card px-3 text-[15px] outline-none transition-colors focus:border-ink/40" />
          </label>
          {error && <p className="text-[13px] text-gap">Wrong user or password</p>}
          <button className="mt-2 h-11 w-full rounded-[10px] bg-ink text-[15px] font-medium text-white transition-colors hover:bg-ink/90">
            Sign in
          </button>
        </form>
      </div>
    </main>
  );
}
