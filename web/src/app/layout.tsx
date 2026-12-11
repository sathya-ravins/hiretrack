import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";

import { auth, signOut } from "@/auth";

import "./globals.css";

export const metadata: Metadata = {
  title: "hiretrack",
  description: "A job application tracker that measures when companies go quiet.",
};

export default async function RootLayout({ children }: { children: ReactNode }) {
  const session = await auth();
  return (
    <html lang="en-GB">
      <body>
        <header className="masthead">
          <Link href="/" className="wordmark">
            hiretrack
          </Link>
          {session?.user?.email && (
            <nav aria-label="Main">
              <Link href="/">Board</Link>
              <Link href="/applications/new">New application</Link>
              <Link href="/cv">CV versions</Link>
              <Link href="/insights">Insights</Link>
              <form
                action={async () => {
                  "use server";
                  await signOut({ redirectTo: "/signin" });
                }}
              >
                <button type="submit" className="quiet">
                  Sign out
                </button>
              </form>
            </nav>
          )}
        </header>
        <main className="page">{children}</main>
      </body>
    </html>
  );
}
