import Link from "next/link";
import { redirect } from "next/navigation";

import { AuthShell } from "@/components/auth-shell";
import { getSession } from "@/lib/session";

import { SignupForm } from "./signup-form";

export const dynamic = "force-dynamic";

export default async function SignupPage() {
  if (await getSession()) redirect("/dashboard");
  return (
    <AuthShell wide>
      <h1 className="mt-10 text-[28px] font-medium leading-tight tracking-[-0.01em]">Set up your shop</h1>
      <p className="mt-2 text-[14px] leading-relaxed text-ink-2">
        Free, and no password. You sign in with a code StockBook sends to your chat.
      </p>
      <SignupForm />
      <p className="mt-6 border-t border-ink/8 pt-5 text-[14px] text-ink-2">
        Already set up?{" "}
        <Link href="/login" className="font-medium text-blue-deep transition-colors hover:text-blue">Sign in</Link>
      </p>
    </AuthShell>
  );
}
