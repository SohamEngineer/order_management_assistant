import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { MenuItemDetails } from "@/components/menu/menu-item-details";
import { SiteHeader } from "@/components/site-header";

export const metadata: Metadata = { title: "Dish details" };

async function Details({ params }: Pick<PageProps<"/menu/[id]">, "params">) {
  const { id } = await params;
  return <MenuItemDetails key={id} id={id} />;
}

export default function MenuItemPage({ params }: PageProps<"/menu/[id]">) {
  return (
    <>
      <SiteHeader />
      <main className="mx-auto flex w-full max-w-6xl flex-col gap-6 px-4 py-8 sm:px-8">
        <Link href="/menu" className="w-fit rounded text-sm font-bold text-accent">
          Back to the menu
        </Link>
        <Suspense fallback={<p className="text-muted">Loading…</p>}>
          <Details params={params} />
        </Suspense>
      </main>
    </>
  );
}
