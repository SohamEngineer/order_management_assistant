import type { Metadata } from "next";

import { AdminPanel } from "@/components/account/admin-panel";

export const metadata: Metadata = { title: "Admin" };

export default function AdminPage() {
  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-md flex-col gap-6 px-4 py-8">
      <AdminPanel />
    </main>
  );
}
