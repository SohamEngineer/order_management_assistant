"use client";

import type { Route } from "next";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";

import { secondaryButton } from "@/components/ui/button-styles";
import { LoadError } from "@/components/ui/load-error";
import { cn } from "@/lib/cn";
import { menuUrl, readMenuQuery } from "@/lib/menu-query";
import { useLoad } from "@/lib/use-load";
import { listCategories, listMenu, type MenuQuery } from "@/services/menu";

import { MenuFilters } from "./menu-filters";
import { MenuItemCard } from "./menu-item-card";

const GRID = "grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4";

export function MenuSkeleton() {
  return (
    <div className={GRID}>
      <p className="sr-only">Loading the menu…</p>
      {Array.from({ length: 8 }, (_, index) => (
        <div key={index} className="h-72 animate-pulse rounded-2xl bg-border/50" />
      ))}
    </div>
  );
}

export function MenuBrowser() {
  const router = useRouter();
  const query = readMenuQuery(useSearchParams());
  const menu = useLoad(menuUrl(query, { page: query.page }), () => listMenu(query));
  const categories = useLoad("categories", listCategories);

  function change(values: MenuQuery, typing = false) {
    // Read the address now: another filter may have changed since this was drawn.
    const current = readMenuQuery(new URLSearchParams(window.location.search));
    const url = menuUrl(current, values) as Route;
    // Typing would otherwise fill the history with half-typed words.
    if (typing) router.replace(url, { scroll: false });
    else router.push(url, { scroll: false });
  }

  return (
    <div className="flex flex-col gap-6">
      <MenuFilters query={query} categories={categories.data ?? []} onChange={change} />
      <Results
        query={query}
        menu={menu}
        onRetry={() => {
          menu.reload();
          categories.reload();
        }}
      />
    </div>
  );
}

function Results({
  query,
  menu,
  onRetry,
}: {
  query: MenuQuery;
  menu: ReturnType<typeof useLoad<Awaited<ReturnType<typeof listMenu>>>>;
  onRetry: () => void;
}) {
  if (menu.error && !menu.loading) return <LoadError message={menu.error} onRetry={onRetry} />;
  if (!menu.data) return <MenuSkeleton />;

  const { items, page, total, total_pages: pages } = menu.data;
  return (
    <>
      <p role="status" className="text-sm text-muted">
        {menu.loading ? "Updating…" : `${total} ${total === 1 ? "dish" : "dishes"}`}
      </p>
      {items.length === 0 ? (
        <div className="flex flex-col items-start gap-4 rounded-2xl border border-border bg-surface p-6">
          <p>No dishes match these filters.</p>
          <Link href="/menu" className={secondaryButton}>
            Clear filters
          </Link>
        </div>
      ) : (
        <ul className={cn(GRID, "transition-opacity", menu.loading && "opacity-60")}>
          {items.map((item) => (
            <li key={item.id}>
              <MenuItemCard item={item} />
            </li>
          ))}
        </ul>
      )}
      {pages > 1 && items.length > 0 && (
        <nav aria-label="Pages" className="flex items-center justify-center gap-4">
          {page > 1 && (
            <Link href={menuUrl(query, { page: page - 1 }) as Route} className={secondaryButton}>
              Previous
            </Link>
          )}
          <p className="text-sm text-muted">
            Page {page} of {pages}
          </p>
          {page < pages && (
            <Link href={menuUrl(query, { page: page + 1 }) as Route} className={secondaryButton}>
              Next
            </Link>
          )}
        </nav>
      )}
    </>
  );
}
