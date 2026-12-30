"use client";

import Link from "next/link";

import { primaryButton, secondaryButton } from "@/components/ui/button-styles";
import { useAuth } from "@/context/auth-context";

export function AccountNav() {
  const { user, logout } = useAuth();

  if (!user) {
    return (
      <div className="flex flex-wrap gap-3">
        <Link href="/login" className={primaryButton}>
          Sign in
        </Link>
        <Link href="/signup" className={secondaryButton}>
          Create account
        </Link>
      </div>
    );
  }

  return (
    <div className="flex flex-wrap items-center gap-3">
      <p className="w-full text-sm text-muted">Signed in as {user.full_name}</p>
      <Link href="/profile" className={primaryButton}>
        My profile
      </Link>
      {user.role === "ADMIN" && (
        <Link href="/admin" className={secondaryButton}>
          Admin
        </Link>
      )}
      <button type="button" onClick={logout} className={secondaryButton}>
        Sign out
      </button>
    </div>
  );
}
