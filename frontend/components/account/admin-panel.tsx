"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { RequireAuth } from "@/components/require-auth";
import { api, API_PREFIX } from "@/lib/api";

function AdminCheck() {
  const [message, setMessage] = useState("Checking admin access…");

  useEffect(() => {
    api
      .get(`${API_PREFIX}/admin/ping`)
      .then(() => setMessage("Admin access confirmed by the server."))
      .catch(() => setMessage("The server refused admin access."));
  }, []);

  return <p role="status">{message}</p>;
}

export function AdminPanel() {
  return (
    <>
      <Link href="/" className="text-sm font-semibold text-accent">
        Home
      </Link>
      <h1 className="text-2xl font-extrabold tracking-tight">Admin</h1>
      <RequireAuth role="ADMIN">
        <AdminCheck />
      </RequireAuth>
    </>
  );
}
