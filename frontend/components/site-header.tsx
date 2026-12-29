"use client";

import Link from "next/link";

import { Logo } from "@/components/auth/logo";
import { ThemeToggle } from "@/components/theme-toggle";
import { useAuth } from "@/context/auth-context";

const link = "rounded-lg px-3 py-2 text-sm font-bold text-muted transition hover:text-accent";

export function SiteHeader() {
  const { user, loading } = useAuth();
  return (
    <header className="border-b border-border bg-surface">
      <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3 sm:px-8">
        <Link href="/" className="mr-auto rounded-xl">
          <Logo />
        </Link>
        <nav aria-label="Main" className="order-last -mx-3 flex w-full sm:order-none sm:w-auto">
          <Link href="/menu" className={link}>
            Menu
          </Link>
          {user?.role === "ADMIN" && (
            <Link href="/admin" className={link}>
              Admin
            </Link>
          )}
          {!loading && (
            <Link href={user ? "/profile" : "/login"} className={link}>
              {user ? "My profile" : "Sign in"}
            </Link>
          )}
        </nav>
        <ThemeToggle />
      </div>
    </header>
  );
}
