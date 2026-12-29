import Link from "next/link";

import { AccountNav } from "@/components/account-nav";
import { Logo } from "@/components/auth/logo";
import { BackendStatus } from "@/components/backend-status";
import { ThemeToggle } from "@/components/theme-toggle";
import { ArrowRightIcon } from "@/components/ui/icons";

export default function HomePage() {
  return (
    <main className="relative flex min-h-dvh flex-col overflow-hidden px-4 py-4 sm:px-8 sm:py-6">
      <div aria-hidden className="pointer-events-none absolute inset-0">
        <div className="absolute -top-40 -right-32 size-96 rounded-full bg-indigo-500/20 blur-3xl" />
        <div className="absolute -bottom-40 -left-32 size-96 rounded-full bg-fuchsia-500/15 blur-3xl" />
      </div>

      <header className="relative flex items-center justify-between gap-3">
        <Logo />
        <ThemeToggle />
      </header>

      <div className="relative mx-auto flex w-full max-w-xl flex-1 flex-col justify-center gap-6 py-10">
        <div>
          <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl">Welcome</h1>
          <p className="mt-2 text-muted">
            Browse the menu, place pickup or dine-in orders, and track them as they are prepared.
          </p>
          <Link
            href="/menu"
            className="mt-4 inline-flex items-center gap-2 rounded-lg font-bold text-accent"
          >
            Browse the menu
            <ArrowRightIcon />
          </Link>
        </div>

        <BackendStatus />

        <AccountNav />
      </div>
    </main>
  );
}
