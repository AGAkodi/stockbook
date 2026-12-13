import { NextResponse, type NextRequest } from "next/server";

import { COOKIE, validSession } from "@/lib/auth";

export async function middleware(req: NextRequest) {
  if (await validSession(req.cookies.get(COOKIE)?.value)) return NextResponse.next();
  return NextResponse.redirect(new URL("/login", req.url));
}

// Everything except the login page and static files needs the demo login.
export const config = { matcher: ["/((?!login|_next/static|_next/image|favicon.ico).*)"] };
