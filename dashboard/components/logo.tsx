// The StockBook mark: an isometric box (stock) with an S on one face and a checklist (the book)
// on the other. Inline SVG so it stays sharp at every size and costs no request.
export function LogoMark({ className = "size-7" }: { className?: string }) {
  return (
    <svg viewBox="0 0 64 64" aria-hidden className={className}>
      <path d="M32 3 L57 17.5 L32 32 L7 17.5 Z" fill="#60a5fa" />
      <path d="M7 17.5 L32 32 L32 61 L7 46.5 Z" fill="#2563eb" />
      <path d="M32 32 L57 17.5 L57 46.5 L32 61 Z" fill="#1e3a8a" />
      <path
        d="M27.5 33.5 L11.5 24.3 L11.5 33.4 L27.5 42.6 L27.5 51.7 L11.5 42.5"
        fill="none" stroke="#fff" strokeWidth="4.2" strokeLinejoin="miter" strokeLinecap="square"
      />
      <g fill="none" stroke="#fff" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round">
        <path d="M36 37.2 l1.6 1.9 l2.6 -4.3" /><path d="M43.5 34.5 L52.5 29.3" />
        <path d="M36 44.2 l1.6 1.9 l2.6 -4.3" /><path d="M43.5 41.5 L52.5 36.3" />
        <path d="M36 51.2 l1.6 1.9 l2.6 -4.3" /><path d="M43.5 48.5 L52.5 43.3" />
      </g>
    </svg>
  );
}

// Mark plus the two-tone wordmark. Text size comes from the parent.
export function Logo({ markClassName }: { markClassName?: string }) {
  return (
    <span className="inline-flex items-center gap-2">
      <LogoMark className={markClassName} />
      <span className="font-semibold tracking-[-0.02em]">
        Stock<span className="text-blue">Book</span>
      </span>
    </span>
  );
}
