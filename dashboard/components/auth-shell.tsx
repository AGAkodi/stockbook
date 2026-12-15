import Link from "next/link";

// The sky-gradient frame shared by the sign-in and sign-up pages.
export function AuthShell({ children, wide }: { children: React.ReactNode; wide?: boolean }) {
  return (
    <main className="grid min-h-dvh place-items-center bg-[linear-gradient(180deg,#bcd9f7_0%,#e8f2fd_60%,#ffffff_100%)] p-6 text-ink">
      <div className={`glass w-full rounded-[24px] p-8 ${wide ? "max-w-[34rem]" : "max-w-[25rem]"}`}>
        <Link href="/" className="flex items-center gap-2 text-[17px] font-medium">
          <span aria-hidden className="grad-blue grid size-7 place-items-center rounded-[8px] text-[14px] font-semibold text-white">₦</span>
          stockbook
        </Link>
        {children}
      </div>
    </main>
  );
}

export const inputClass =
  "mt-1.5 h-11 w-full rounded-[10px] border border-ink/12 bg-white px-3 text-[15px] outline-none transition-colors placeholder:text-ink-3/70 focus:border-blue focus-visible:ring-2 focus-visible:ring-blue/20";

export const primaryButton =
  "grad-blue h-11 w-full rounded-full text-[15px] font-medium text-white shadow-[0_6px_16px_rgba(29,78,216,0.25)] transition-opacity hover:opacity-90 disabled:opacity-60";

export function Field({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  return (
    <label className="block">
      <span className="text-[13px] text-ink-2">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-[12px] text-ink-3">{hint}</span>}
    </label>
  );
}

export function Notice({ tone, children }: { tone: "error" | "info"; children: React.ReactNode }) {
  return (
    <p
      role={tone === "error" ? "alert" : "status"}
      className={`rounded-[10px] px-3 py-2 text-[13px] ${
        tone === "error" ? "bg-gap-soft text-orange-deep" : "bg-sky-2 text-ink-2"
      }`}
    >
      {children}
    </p>
  );
}
