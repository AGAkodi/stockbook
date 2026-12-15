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
    <main className="grid min-h-dvh place-items-center bg-[linear-gradient(180deg,#bcd9f7_0%,#e8f2fd_60%,#ffffff_100%)] p-6 text-ink">
      <div className="glass w-full max-w-[24rem] rounded-[24px] p-8">
        <Link href="/" className="flex items-center gap-2 text-[17px] font-medium">
          <span aria-hidden className="grad-blue grid size-7 place-items-center rounded-[8px] text-[14px] font-semibold text-white">₦</span>
          stockbook
        </Link>
        <h1 className="mt-10 text-[28px] font-medium leading-tight tracking-[-0.01em]">Owner sign in</h1>
        <p className="mt-2 text-[14px] text-ink-2">The demo login for Mama Ngozi Provisions</p>
        <form action={login} className="mt-8 space-y-3">
          <label className="block">
            <span className="text-[13px] text-ink-2">User</span>
            <input name="user" autoComplete="username" required
              className="mt-1.5 h-11 w-full rounded-[10px] border border-ink/12 bg-white px-3 text-[15px] outline-none transition-colors focus:border-blue" />
          </label>
          <label className="block">
            <span className="text-[13px] text-ink-2">Password</span>
            <input name="password" type="password" required autoComplete="current-password"
              className="mt-1.5 h-11 w-full rounded-[10px] border border-ink/12 bg-white px-3 text-[15px] outline-none transition-colors focus:border-blue" />
          </label>
          {error && <p className="text-[13px] text-gap">Wrong user or password</p>}
          <button className="grad-blue mt-2 h-11 w-full rounded-full text-[15px] font-medium text-white shadow-[0_6px_16px_rgba(29,78,216,0.25)] transition-opacity hover:opacity-90">
            Sign in
          </button>
        </form>
      </div>
    </main>
  );
}
