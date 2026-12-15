"use client";

import { useActionState } from "react";

import { addMember, type TeamState } from "./actions";

const input =
  "h-10 w-full rounded-[10px] border border-black/10 bg-white px-3 text-[14px] outline-none transition-colors placeholder:text-text-3/70 focus:border-blue focus-visible:ring-2 focus-visible:ring-blue/20 disabled:bg-graphite-bg";

export function AddMemberForm({ disabled }: { disabled: boolean }) {
  const [state, action, pending] = useActionState<TeamState, FormData>(addMember, {});

  return (
    <form action={action} className="space-y-3">
      <div key={state.n ?? 0} className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto]">
        <input name="name" required minLength={2} maxLength={60} defaultValue={state.values?.name} placeholder="Name" aria-label="Name" disabled={disabled} className={input} />
        <input name="phone" type="tel" required inputMode="tel" defaultValue={state.values?.phone} placeholder="0803 123 4567" aria-label="Phone number" disabled={disabled} className={input} />
        <button
          disabled={disabled || pending}
          className="grad-blue h-10 rounded-full px-5 text-[14px] font-medium text-white shadow-[0_4px_12px_rgba(29,78,216,0.2)] transition-opacity hover:opacity-90 disabled:opacity-50"
        >
          {pending ? "Adding…" : "Add person"}
        </button>
      </div>
      {state.error && !pending && <p role="alert" className="text-[13px] text-orange-deep">{state.error}</p>}
      {state.added && (
        <p role="status" className="text-[13px] text-text-2">
          Added {state.added}. Ask them to open StockBook on Telegram and tap Share my phone number.
        </p>
      )}
    </form>
  );
}
