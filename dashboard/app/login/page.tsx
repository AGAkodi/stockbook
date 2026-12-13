import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { COOKIE, checkLogin, sessionToken } from "@/lib/auth";

async function login(form: FormData) {
  "use server";
  const user = String(form.get("user") ?? "");
  if (!checkLogin(user, String(form.get("password") ?? ""))) redirect("/login?error=1");
  (await cookies()).set(COOKIE, await sessionToken(user), {
    httpOnly: true, sameSite: "lax", secure: process.env.NODE_ENV === "production",
    maxAge: 60 * 60 * 24 * 7, path: "/",
  });
  redirect("/");
}

export default async function LoginPage({
  searchParams,
}: { searchParams: Promise<{ error?: string }> }) {
  const { error } = await searchParams;
  return (
    <main className="flex min-h-dvh items-center justify-center bg-muted/40 p-4">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle className="text-xl">StockBook</CardTitle>
          <p className="text-sm text-muted-foreground">Owner dashboard (demo)</p>
        </CardHeader>
        <CardContent>
          <form action={login} className="space-y-3">
            <input name="user" placeholder="User" autoComplete="username" required
              className="w-full rounded-md border bg-background px-3 py-2 text-sm" />
            <input name="password" type="password" placeholder="Password" required
              autoComplete="current-password"
              className="w-full rounded-md border bg-background px-3 py-2 text-sm" />
            {error && <p className="text-sm text-destructive">Wrong user or password.</p>}
            <button className="w-full rounded-md bg-primary px-3 py-2 text-sm font-medium text-primary-foreground">
              Sign in
            </button>
          </form>
        </CardContent>
      </Card>
    </main>
  );
}
