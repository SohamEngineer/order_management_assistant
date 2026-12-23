"use client";

import Link from "next/link";

import { useAuth } from "@/context/auth-context";

const primary =
  "rounded-xl bg-linear-to-r from-indigo-600 to-violet-600 px-5 py-2.5 text-sm font-bold text-white shadow-lg shadow-indigo-600/30 transition hover:shadow-xl";
const secondary =
  "rounded-xl border border-border bg-surface px-5 py-2.5 text-sm font-bold transition hover:border-accent hover:text-accent";

export function AccountNav() {
  const { user, logout } = useAuth();

  if (!user) {
    return (
      <div className="flex flex-wrap gap-3">
        <Link href="/login" className={primary}>
          Sign in
        </Link>
        <Link href="/signup" className={secondary}>
          Create account
        </Link>
      </div>
    );
  }

  return (
    <div className="flex flex-wrap items-center gap-3">
      <p className="w-full text-sm text-muted">Signed in as {user.full_name}</p>
      <Link href="/profile" className={primary}>
        My profile
      </Link>
      {user.role === "ADMIN" && (
        <Link href="/admin" className={secondary}>
          Admin
        </Link>
      )}
      <button type="button" onClick={logout} className={secondary}>
        Sign out
      </button>
    </div>
  );
}
