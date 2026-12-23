"use client";

import type { Route } from "next";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { useAuth } from "@/context/auth-context";
import type { User } from "@/services/auth";

/**
 * Hides a page from signed-out users. This is for convenience only: the backend
 * checks every request, which is what actually protects the data.
 */
export function RequireAuth({ role, children }: { role?: User["role"]; children: ReactNode }) {
  const { user, loading } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (!loading && !user) router.replace(`/login?next=${encodeURIComponent(pathname)}` as Route);
  }, [loading, user, pathname, router]);

  if (loading || !user) return <p className="text-muted">Checking your session…</p>;
  if (role && user.role !== role) {
    return <p role="alert">You do not have permission to see this page.</p>;
  }
  return children;
}
