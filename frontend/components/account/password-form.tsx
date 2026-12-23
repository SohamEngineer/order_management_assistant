"use client";

import { useState } from "react";

import { PasswordField } from "@/components/ui/fields";
import { FormAlert } from "@/components/ui/form-alert";
import { SubmitButton } from "@/components/ui/submit-button";
import { passwordChangeSchema } from "@/lib/schemas";
import { useForm } from "@/lib/use-form";
import { changePassword } from "@/services/auth";

export function PasswordForm() {
  const [saved, setSaved] = useState(false);
  const form = useForm({
    initialValues: { current_password: "", new_password: "" },
    schema: passwordChangeSchema,
    onSubmit: async (change, { reset }) => {
      setSaved(false);
      await changePassword(change);
      reset();
      setSaved(true);
    },
  });

  return (
    <form {...form.formProps} className="flex flex-col gap-4">
      <h2 className="text-lg font-bold">Change password</h2>
      {form.formError && <FormAlert message={form.formError} />}
      <PasswordField
        label="Current password"
        autoComplete="current-password"
        {...form.field("current_password")}
      />
      <PasswordField
        label="New password"
        autoComplete="new-password"
        {...form.field("new_password")}
      />
      <SubmitButton pending={form.pending} pendingLabel="Changing…">
        Change password
      </SubmitButton>
      <p role="status" className="text-sm text-success">
        {saved ? "Your password was changed." : ""}
      </p>
    </form>
  );
}
