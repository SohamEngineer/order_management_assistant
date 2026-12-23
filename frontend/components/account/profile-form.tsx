"use client";

import { useState } from "react";

import { InputField } from "@/components/ui/fields";
import { FormAlert } from "@/components/ui/form-alert";
import { UserIcon } from "@/components/ui/icons";
import { SubmitButton } from "@/components/ui/submit-button";
import { useAuth } from "@/context/auth-context";
import { profileSchema } from "@/lib/schemas";
import { useForm } from "@/lib/use-form";
import { updateProfile, type User } from "@/services/auth";

export function ProfileForm({ user }: { user: User }) {
  const { setUser } = useAuth();
  const [saved, setSaved] = useState(false);
  const form = useForm({
    initialValues: { full_name: user.full_name, phone: user.phone ?? "" },
    schema: profileSchema,
    onSubmit: async (profile) => {
      setSaved(false);
      setUser(await updateProfile(profile));
      setSaved(true);
    },
  });

  return (
    <form {...form.formProps} className="flex flex-col gap-4">
      <h2 className="text-lg font-bold">Your details</h2>
      <p className="text-sm text-muted">{user.email}</p>
      {form.formError && <FormAlert message={form.formError} />}
      <InputField
        label="Full name"
        autoComplete="name"
        icon={<UserIcon />}
        {...form.field("full_name")}
      />
      <InputField
        label="Phone (optional)"
        type="tel"
        autoComplete="tel"
        icon={<UserIcon />}
        {...form.field("phone")}
      />
      <SubmitButton pending={form.pending} pendingLabel="Saving…">
        Save details
      </SubmitButton>
      <p role="status" className="text-sm text-success">
        {saved ? "Your details were saved." : ""}
      </p>
    </form>
  );
}
