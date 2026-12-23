import type { Metadata } from "next";

import { ProfilePanel } from "@/components/account/profile-panel";

export const metadata: Metadata = { title: "My profile" };

export default function ProfilePage() {
  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-md flex-col gap-8 px-4 py-8">
      <ProfilePanel />
    </main>
  );
}
