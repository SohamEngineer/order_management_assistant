"use client";

import Link from "next/link";

import { RequireAuth } from "@/components/require-auth";
import { useAuth } from "@/context/auth-context";

import { PasswordForm } from "./password-form";
import { ProfileForm } from "./profile-form";

export function ProfilePanel() {
  const { user, logout } = useAuth();
  return (
    <>
      <div className="flex items-center justify-between">
        <Link href="/" className="text-sm font-semibold text-accent">
          Home
        </Link>
        {user && (
          <button type="button" onClick={logout} className="text-sm font-semibold text-accent">
            Sign out
          </button>
        )}
      </div>
      <h1 className="text-2xl font-extrabold tracking-tight">My profile</h1>
      <RequireAuth>
        {user && (
          <>
            <ProfileForm key={user.id} user={user} />
            <PasswordForm />
          </>
        )}
      </RequireAuth>
    </>
  );
}
