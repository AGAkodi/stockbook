// Demo login: one owner account from env (DASHBOARD_USER / DASHBOARD_PASSWORD).
// The session cookie is an HMAC of the user name, so it can't be forged without the secret.

export const COOKIE = "sb_session";

async function key(): Promise<CryptoKey> {
  const secret = process.env.SESSION_SECRET;
  if (!secret || secret.length < 16) throw new Error("SESSION_SECRET must be set (16+ chars)");
  return crypto.subtle.importKey(
    "raw", new TextEncoder().encode(secret), { name: "HMAC", hash: "SHA-256" }, false,
    ["sign", "verify"],
  );
}

function hex(buf: ArrayBuffer): string {
  return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

export async function sessionToken(user: string): Promise<string> {
  const sig = await crypto.subtle.sign("HMAC", await key(), new TextEncoder().encode(user));
  return `${user}.${hex(sig)}`;
}

export async function validSession(token: string | undefined): Promise<boolean> {
  if (!token || !token.includes(".")) return false;
  const user = token.slice(0, token.lastIndexOf("."));
  if (user !== process.env.DASHBOARD_USER) return false;
  const expected = await sessionToken(user);
  if (expected.length !== token.length) return false;
  let diff = 0;
  for (let i = 0; i < token.length; i++) diff |= token.charCodeAt(i) ^ expected.charCodeAt(i);
  return diff === 0;
}

export function checkLogin(user: string, password: string): boolean {
  const u = process.env.DASHBOARD_USER, p = process.env.DASHBOARD_PASSWORD;
  return Boolean(u && p && user === u && password === p);
}
