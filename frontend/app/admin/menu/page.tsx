import type { Metadata } from "next";

import { AdminShell } from "@/components/admin/admin-shell";
import { MenuManager } from "@/components/admin/menu-manager";

export const metadata: Metadata = { title: "Manage menu items" };

export default function AdminMenuPage() {
  return (
    <AdminShell>
      <MenuManager />
    </AdminShell>
  );
}
