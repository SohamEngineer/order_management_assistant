"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const PAGES = [
  { href: "/admin", label: "Overview" },
  { href: "/admin/menu", label: "Menu items" },
  { href: "/admin/categories", label: "Categories" },
] as const;

export function AdminNav() {
  const pathname = usePathname();
  return (
    <nav aria-label="Admin" className="flex flex-wrap gap-x-6 border-b border-border">
      {PAGES.map(({ href, label }) => (
        <Link
          key={href}
          href={href}
          aria-current={pathname === href ? "page" : undefined}
          className="-mb-px border-b-2 border-transparent py-3 text-sm font-bold text-muted transition hover:text-accent aria-[current=page]:border-accent aria-[current=page]:text-foreground"
        >
          {label}
        </Link>
      ))}
    </nav>
  );
}
