import { NextResponse, type NextRequest } from "next/server";

import { COOKIE, readSession } from "@/lib/auth";

export async function middleware(req: NextRequest) {
  if (await readSession(req.cookies.get(COOKIE)?.value)) return NextResponse.next();
  return NextResponse.redirect(new URL("/login", req.url));
}

// The landing, sign-in and sign-up pages are public; the owner dashboard needs a session.
export const config = { matcher: ["/dashboard/:path*"] };
