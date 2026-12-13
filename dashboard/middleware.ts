import { NextResponse, type NextRequest } from "next/server";

import { COOKIE, validSession } from "@/lib/auth";

export async function middleware(req: NextRequest) {
  if (await validSession(req.cookies.get(COOKIE)?.value)) return NextResponse.next();
  return NextResponse.redirect(new URL("/login", req.url));
}

// The landing page is public; the owner dashboard needs the demo login.
export const config = { matcher: ["/dashboard/:path*"] };
