import { cookies } from "next/headers";
import Link from "next/link";
import { MessageCircle, Phone, LogIn } from "lucide-react";

import { AuthShell, primaryButton } from "@/components/auth-shell";
import { chatLink } from "@/lib/backend";

export const dynamic = "force-dynamic";

export default async function SignupDone() {
  const shop = (await cookies()).get("sb_new_shop")?.value;
  const link = await chatLink();
  const steps = [
    { icon: MessageCircle, title: "Open StockBook on Telegram", body: link ? "Tap the button below, then press Start" : "Search for the StockBook bot, then press Start" },
    { icon: Phone, title: "Tap Share my phone number", body: "Use the same number you signed up with. Your staff do the same with theirs" },
    { icon: LogIn, title: "Sign in here", body: "Enter your number and the code StockBook sends you" },
  ];
  return (
    <AuthShell>
      <h1 className="mt-10 text-[28px] font-medium leading-tight tracking-[-0.01em]">
        {shop ? `${shop} is set up` : "Your shop is set up"}
      </h1>
      <p className="mt-2 text-[14px] text-ink-2">Three quick steps and you&apos;re in.</p>
      <ol className="mt-8 space-y-4">
        {steps.map((s, i) => (
          <li key={s.title} className="flex gap-3">
            <span className="grid size-8 shrink-0 place-items-center rounded-full bg-sky-2 text-blue">
              <s.icon className="size-4" strokeWidth={1.5} />
            </span>
            <div>
              <p className="text-[14px] font-medium"><span className="font-mono text-orange-deep">{i + 1}</span> {s.title}</p>
              <p className="mt-0.5 text-[13px] leading-relaxed text-ink-2">{s.body}</p>
            </div>
          </li>
        ))}
      </ol>
      <div className="mt-8 space-y-3">
        {link && (
          <a href={link} target="_blank" rel="noreferrer" className={`${primaryButton} grid place-items-center`}>
            Open StockBook on Telegram
          </a>
        )}
        <Link href="/login" className="grid h-11 place-items-center rounded-full border border-ink/12 bg-white text-[15px] font-medium transition-colors hover:border-blue hover:text-blue-deep">
          Sign in
        </Link>
      </div>
    </AuthShell>
  );
}
