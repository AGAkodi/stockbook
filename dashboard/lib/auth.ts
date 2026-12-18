// Dashboard sessions. The token format matches backend/app/auth.py exactly:
//   v1.<base64url JSON payload>.<hex HMAC-SHA256 of "v1.<payload>">
// Owners get a token from the backend after entering the code the bot sent them. The demo
// login (env DASHBOARD_USER / DASHBOARD_PASSWORD) gets a read-only "demo" token made here.
// Works in the Edge middleware and in Node, so it only uses Web Crypto.

export const COOKIE = "sb_session";
export const PENDING = "sb_pending"; // the phone waiting for a code, for 10 minutes
export const SESSION_DAYS = 7;

export type Session = {
  sid: string;
  shop: string;
  name: string;
  role: "owner" | "demo";
  exp: number;
};

const enc = new TextEncoder();

async function key(): Promise<CryptoKey> {
  // Trimmed: a stray space or newline pasted into the host's settings would otherwise make every
  // token the backend signs look forged, and owners would be sent back to sign-in.
  const secret = process.env.SESSION_SECRET?.trim();
  if (!secret || secret.length < 16) throw new Error("SESSION_SECRET must be set (16+ chars)");
  return crypto.subtle.importKey(
    "raw", enc.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"],
  );
}

function hex(buf: ArrayBuffer): string {
  return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

function b64url(text: string): string {
  const bytes = enc.encode(text);
  let bin = "";
  for (const b of bytes) bin += String.fromCharCode(b);
  return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

function unb64url(text: string): string {
  const pad = "=".repeat((4 - (text.length % 4)) % 4);
  const bin = atob(text.replace(/-/g, "+").replace(/_/g, "/") + pad);
  return new TextDecoder().decode(Uint8Array.from(bin, (c) => c.charCodeAt(0)));
}

async function sign(body: string): Promise<string> {
  return hex(await crypto.subtle.sign("HMAC", await key(), enc.encode(body)));
}

function sameString(a: string, b: string): boolean {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

export async function makeToken(payload: Session): Promise<string> {
  const body = `v1.${b64url(JSON.stringify(payload))}`;
  return `${body}.${await sign(body)}`;
}

export async function readSession(token: string | undefined): Promise<Session | null> {
  const parts = token?.split(".") ?? [];
  if (parts.length !== 3 || parts[0] !== "v1") return null;
  const [version, body, sig] = parts;
  if (!sameString(sig, await sign(`${version}.${body}`))) return null;
  try {
    const s = JSON.parse(unb64url(body)) as Session;
    if (typeof s.exp !== "number" || s.exp * 1000 < Date.now()) return null;
    if (s.role !== "owner" && s.role !== "demo") return null;
    if (typeof s.shop !== "string" || typeof s.sid !== "string") return null;
    return s;
  } catch {
    return null;
  }
}

export function demoLoginEnabled(): boolean {
  return Boolean(process.env.DASHBOARD_USER && process.env.DASHBOARD_PASSWORD);
}

export function checkDemoLogin(user: string, password: string): boolean {
  const u = process.env.DASHBOARD_USER, p = process.env.DASHBOARD_PASSWORD;
  return Boolean(u && p && sameString(user, u) && sameString(password, p));
}
