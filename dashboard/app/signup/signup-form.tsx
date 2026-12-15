"use client";

import { Plus, X } from "lucide-react";
import { useActionState, useState } from "react";

import { Field, Notice, inputClass, primaryButton } from "@/components/auth-shell";

import { signup, type SignupState } from "./actions";

const MAX_STAFF = 10;

export function SignupForm() {
  const [state, action, pending] = useActionState<SignupState, FormData>(signup, {});
  return (
    <form action={action} className="mt-8 space-y-4">
      {/* Remount with the returned values after each failed try, since React clears the form. */}
      <Fields key={state.n ?? 0} values={state.values} />
      {state.error && !pending && <Notice tone="error">{state.error}</Notice>}
      <button disabled={pending} className={primaryButton}>
        {pending ? "Setting up your shop…" : "Set up my shop"}
      </button>
    </form>
  );
}

function Fields({ values }: { values: SignupState["values"] }) {
  const start = values?.staff.length ? values.staff : [{ name: "", phone: "" }];
  const [rows, setRows] = useState(() => start.map((s, i) => ({ id: i, ...s })));
  const [next, setNext] = useState(start.length);

  return (
    <>
      <Field label="Shop name">
        <input name="shop_name" required minLength={2} maxLength={80} defaultValue={values?.shop_name}
          placeholder="Mama Ngozi Provisions, Minna" className={inputClass} />
      </Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Your name">
          <input name="owner_name" required minLength={2} maxLength={60} autoComplete="name"
            defaultValue={values?.owner_name} placeholder="Ngozi Okafor" className={inputClass} />
        </Field>
        <Field label="Your phone number">
          <input name="phone" type="tel" required autoComplete="tel" inputMode="tel"
            defaultValue={values?.phone} placeholder="0803 123 4567" className={inputClass} />
        </Field>
      </div>

      <fieldset className="rounded-[14px] border border-ink/8 bg-white/50 p-4">
        <legend className="px-1 text-[13px] text-ink-2">Staff who will send photos and cash counts</legend>
        <p className="text-[12px] text-ink-3">Optional. You can add or remove people later.</p>
        <div className="mt-3 space-y-2">
          {rows.map((row) => (
            <div key={row.id} className="grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)_32px] gap-2">
              <input name="staff_name" aria-label="Staff name" maxLength={60} defaultValue={row.name}
                placeholder="Name" className={`${inputClass} mt-0`} />
              <input name="staff_phone" aria-label="Staff phone" type="tel" inputMode="tel"
                defaultValue={row.phone} placeholder="0803 123 4567" className={`${inputClass} mt-0`} />
              <button
                type="button" aria-label="Remove this row"
                onClick={() => setRows((r) => (r.length > 1 ? r.filter((x) => x.id !== row.id) : r))}
                className="grid size-8 place-items-center self-center rounded-[8px] text-ink-3 transition-colors hover:bg-sky-2 hover:text-ink"
              >
                <X className="size-4" strokeWidth={1.5} />
              </button>
            </div>
          ))}
        </div>
        {rows.length < MAX_STAFF && (
          <button
            type="button"
            onClick={() => { setRows((r) => [...r, { id: next, name: "", phone: "" }]); setNext((n) => n + 1); }}
            className="mt-3 flex items-center gap-1.5 text-[13px] text-blue-deep transition-colors hover:text-blue"
          >
            <Plus className="size-4" strokeWidth={1.5} /> Add another person
          </button>
        )}
      </fieldset>
    </>
  );
}
