import { cookies } from "next/headers";
import Link from "next/link";
import { redirect } from "next/navigation";

import { AuthShell, Field, Notice, inputClass, primaryButton } from "@/components/auth-shell";
import { PENDING, demoLoginEnabled } from "@/lib/auth";
import { chatLink } from "@/lib/backend";
import { getSession } from "@/lib/session";

import { demoLogin, requestCode, startOver, verifyCode } from "./actions";

export const dynamic = "force-dynamic";

const ERRORS: Record<string, string> = {
  phone: "Enter your phone number with 11 digits, like 0803 123 4567",
  slow: "Too many tries. Wait 15 minutes, then try again",
  down: "StockBook can't be reached right now. Try again in a minute",
  code: "That code is wrong or has expired. Check the latest message from StockBook, or send a new code",
  expired: "That took a while. Enter your number again for a fresh code",
  demo: "Wrong demo user or password",
  demoslow: "Too many wrong tries. Wait 15 minutes, then try again",
  noshop: "The demo shop isn't set up yet",
};

function mask(phone: string): string {
  const d = phone.replace(/\D/g, "");
  return d.length < 8 ? phone : `${d.slice(0, 4)} *** ${d.slice(-4)}`;
}

export default async function LoginPage({
  searchParams,
}: { searchParams: Promise<{ error?: string; sent?: string; demo?: string }> }) {
  if (await getSession()) redirect("/dashboard");
  const { error, sent, demo } = await searchParams;
  const pending = (await cookies()).get(PENDING)?.value;
  const message = error ? ERRORS[error] : undefined;
  const demoError = error?.startsWith("demo") || error === "noshop";
  const link = await chatLink();

  return (
    <AuthShell>
      {pending ? (
        <>
          <h1 className="mt-10 text-[28px] font-medium leading-tight tracking-[-0.01em]">Enter your code</h1>
          <p className="mt-2 text-[14px] leading-relaxed text-ink-2">
            If {mask(pending)} owns a shop on StockBook, we sent a 6-digit code to its StockBook chat
            {link && <> on <a href={link} target="_blank" rel="noreferrer" className="text-blue-deep underline underline-offset-2">Telegram</a></>}.
            It works for 10 minutes.
          </p>
          <form action={verifyCode} className="mt-8 space-y-3">
            <Field label="Code">
              <input
                name="code" required autoFocus inputMode="numeric" autoComplete="one-time-code"
                pattern="[0-9 ]{6,7}" maxLength={7} placeholder="123456"
                className={`${inputClass} font-mono text-[20px] tracking-[0.3em]`}
              />
            </Field>
            {message && !demoError && <Notice tone="error">{message}</Notice>}
            {sent && !message && <Notice tone="info">No code? Open the StockBook chat, tap Share my phone number, then send a new code</Notice>}
            <button className={`${primaryButton} mt-2`}>Sign in</button>
          </form>
          <div className="mt-4 flex items-center justify-between text-[13px]">
            <form action={startOver}>
              <button className="text-ink-2 transition-colors hover:text-ink">Use a different number</button>
            </form>
            <form action={requestCode}>
              <input type="hidden" name="phone" value={pending} />
              <button className="text-blue-deep transition-colors hover:text-blue">Send a new code</button>
            </form>
          </div>
        </>
      ) : (
        <>
          <h1 className="mt-10 text-[28px] font-medium leading-tight tracking-[-0.01em]">Owner sign in</h1>
          <p className="mt-2 text-[14px] leading-relaxed text-ink-2">
            No password. We send a code to your StockBook chat.
          </p>
          <form action={requestCode} className="mt-8 space-y-3">
            <Field label="Your phone number">
              <input
                name="phone" type="tel" required autoFocus autoComplete="tel" inputMode="tel"
                placeholder="0803 123 4567" className={inputClass}
              />
            </Field>
            {message && !demoError && <Notice tone="error">{message}</Notice>}
            <button className={`${primaryButton} mt-2`}>Send my code</button>
          </form>
          <p className="mt-5 text-[13px] leading-relaxed text-ink-3">
            First time? Open StockBook{link && <> on <a href={link} target="_blank" rel="noreferrer" className="text-blue-deep underline underline-offset-2">Telegram</a></>} and
            tap <span className="text-ink-2">Share my phone number</span> once, so the code can reach you.
          </p>
          <p className="mt-6 border-t border-ink/8 pt-5 text-[14px] text-ink-2">
            New to StockBook?{" "}
            <Link href="/signup" className="font-medium text-blue-deep transition-colors hover:text-blue">Set up your shop</Link>
          </p>
        </>
      )}

      {demoLoginEnabled() && (
        <details id="demo" open={demoError || demo === "1"} className="group mt-5 rounded-[12px] border border-ink/8 bg-white/50 px-4 py-3">
          <summary className="cursor-pointer list-none text-[13px] text-ink-2 transition-colors hover:text-ink">
            Looking at the demo shop? <span className="text-blue-deep">Use the demo login</span>
          </summary>
          <form action={demoLogin} className="mt-4 space-y-3">
            <Field label="Demo user">
              <input name="user" autoComplete="username" required className={inputClass} />
            </Field>
            <Field label="Demo password">
              <input name="password" type="password" required autoComplete="current-password" className={inputClass} />
            </Field>
            {message && demoError && <Notice tone="error">{message}</Notice>}
            <button className="h-10 w-full rounded-full border border-ink/12 bg-white text-[14px] font-medium text-ink transition-colors hover:border-blue hover:text-blue-deep">
              View the demo shop
            </button>
          </form>
        </details>
      )}
    </AuthShell>
  );
}
