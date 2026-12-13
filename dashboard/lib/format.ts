// Display helpers only. Every figure is computed in Postgres; this file just formats it.

export const TZ = "Africa/Lagos";

/** ₦ with thousands separators; kobo only when there are any (₦84,000, ₦1,250.50). */
export function naira(value: string | number): string {
  const n = Number(value);
  const sign = n < 0 ? "-" : "";
  const abs = Math.abs(n);
  const whole = Number.isInteger(Math.round(abs * 100) / 100);
  const body = abs.toLocaleString("en-NG", {
    minimumFractionDigits: whole ? 0 : 2,
    maximumFractionDigits: 2,
  });
  return `${sign}₦${body}`;
}

export function qty(value: string | number): string {
  return Number(value).toLocaleString("en-NG", { maximumFractionDigits: 1 });
}

export function dayLabel(d: Date | string): string {
  return new Date(d).toLocaleDateString("en-GB", {
    timeZone: TZ, weekday: "short", day: "numeric", month: "short",
  });
}

export function timeLabel(d: Date | string): string {
  return new Date(d)
    .toLocaleTimeString("en-GB", { timeZone: TZ, hour: "numeric", minute: "2-digit", hour12: true })
    .replace(":00", "")
    .replace(" ", "");
}

export function windowLabel(start: Date | string, end: Date | string): string {
  const same = dayLabel(start) === dayLabel(end);
  return same
    ? `${dayLabel(start)}, ${timeLabel(start)} to ${timeLabel(end)}`
    : `${dayLabel(start)} ${timeLabel(start)} to ${dayLabel(end)} ${timeLabel(end)}`;
}
