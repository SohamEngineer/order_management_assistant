import Link from "next/link";

import { Logo } from "@/components/auth/logo";
import { BackendStatus } from "@/components/backend-status";
import { ThemeToggle } from "@/components/theme-toggle";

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
        </div>

        <BackendStatus />

        <div className="flex flex-wrap gap-3">
          <Link
            href="/login"
            className="rounded-xl bg-linear-to-r from-indigo-600 to-violet-600 px-5 py-2.5 text-sm font-bold text-white shadow-lg shadow-indigo-600/30 transition hover:shadow-xl"
          >
            Sign in
          </Link>
          <Link
            href="/signup"
            className="rounded-xl border border-border bg-surface px-5 py-2.5 text-sm font-bold transition hover:border-accent hover:text-accent"
          >
            Create account
          </Link>
        </div>
      </div>
    </main>
  );
}
