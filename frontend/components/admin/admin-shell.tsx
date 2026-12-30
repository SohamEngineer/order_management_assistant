import type { ReactNode } from "react";

import { RequireAuth } from "@/components/require-auth";
import { SiteHeader } from "@/components/site-header";

import { AdminNav } from "./admin-nav";

/**
 * The frame of every admin page. This is used by the pages and not by a layout: a layout that
 * hides its page until the session is known makes Next.js warn about an unrendered page.
 */
export function AdminShell({ children }: { children: ReactNode }) {
  return (
    <>
      <SiteHeader />
      <div className="mx-auto w-full max-w-6xl px-4 pt-2 pb-12 sm:px-8">
        <RequireAuth role="ADMIN">
          <AdminNav />
          <main className="pt-8">{children}</main>
        </RequireAuth>
      </div>
    </>
  );
}
