"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { api, API_PREFIX } from "@/lib/api";

const SECTIONS = [
  {
    href: "/admin/menu",
    title: "Menu items",
    text: "Add dishes, change prices, upload photos and mark dishes as unavailable.",
  },
  {
    href: "/admin/categories",
    title: "Categories",
    text: "Group the dishes, choose their order and hide whole groups.",
  },
] as const;

function AdminCheck() {
  const [message, setMessage] = useState("Checking admin access…");

  useEffect(() => {
    api
      .get(`${API_PREFIX}/admin/ping`)
      .then(() => setMessage("Admin access confirmed by the server."))
      .catch(() => setMessage("The server refused admin access."));
  }, []);

  return (
    <p role="status" className="text-sm text-muted">
      {message}
    </p>
  );
}

export function AdminPanel() {
  return (
    <div className="flex flex-col gap-6">
      <h1 className="text-2xl font-extrabold tracking-tight">Admin</h1>
      <ul className="grid gap-4 sm:grid-cols-2">
        {SECTIONS.map(({ href, title, text }) => (
          <li key={href}>
            <Link
              href={href}
              className="block h-full rounded-2xl border border-border bg-surface p-5 transition hover:border-accent"
            >
              <span className="font-bold">{title}</span>
              <span className="mt-1 block text-sm text-muted">{text}</span>
            </Link>
          </li>
        ))}
      </ul>
      <AdminCheck />
    </div>
  );
}
