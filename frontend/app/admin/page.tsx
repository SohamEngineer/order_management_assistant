import type { Metadata } from "next";

import { AdminPanel } from "@/components/account/admin-panel";
import { AdminShell } from "@/components/admin/admin-shell";

export const metadata: Metadata = { title: "Admin" };

export default function AdminPage() {
  return (
    <AdminShell>
      <AdminPanel />
    </AdminShell>
  );
}
