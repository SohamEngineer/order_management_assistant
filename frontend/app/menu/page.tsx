import type { Metadata } from "next";
import { Suspense } from "react";

import { MenuBrowser, MenuSkeleton } from "@/components/menu/menu-browser";
import { SiteHeader } from "@/components/site-header";

export const metadata: Metadata = {
  title: "Menu",
  description: "Browse, search and filter the restaurant menu.",
};

export default function MenuPage() {
  return (
    <>
      <SiteHeader />
      <main className="mx-auto flex w-full max-w-6xl flex-col gap-6 px-4 py-8 sm:px-8">
        <h1 className="text-3xl font-extrabold tracking-tight">Menu</h1>
        {/* The filters come from the address, which is only known in the browser. */}
        <Suspense fallback={<MenuSkeleton />}>
          <MenuBrowser />
        </Suspense>
      </main>
    </>
  );
}
