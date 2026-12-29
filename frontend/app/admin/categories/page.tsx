import type { Metadata } from "next";

import { AdminShell } from "@/components/admin/admin-shell";
import { CategoryManager } from "@/components/admin/category-manager";

export const metadata: Metadata = { title: "Manage categories" };

export default function AdminCategoriesPage() {
  return (
    <AdminShell>
      <CategoryManager />
    </AdminShell>
  );
}
