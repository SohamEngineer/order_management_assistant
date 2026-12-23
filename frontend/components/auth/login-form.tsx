"use client";

import type { Route } from "next";
import { useRouter } from "next/navigation";

import { Checkbox, InputField, PasswordField } from "@/components/ui/fields";
import { FormAlert } from "@/components/ui/form-alert";
import { MailIcon } from "@/components/ui/icons";
import { SubmitButton } from "@/components/ui/submit-button";
import { useAuth } from "@/context/auth-context";
import { safeNextPath } from "@/lib/next-path";
import { loginSchema } from "@/lib/schemas";
import { useForm } from "@/lib/use-form";

export function LoginForm() {
  const { login } = useAuth();
  const router = useRouter();

  const form = useForm({
    initialValues: { email: "", password: "", remember: true },
    schema: loginSchema,
    onSubmit: async (credentials, { reset }) => {
      const user = await login(credentials);
      reset();
      const next = new URLSearchParams(window.location.search).get("next");
      const home = user.role === "ADMIN" ? "/admin" : "/profile";
      router.replace(safeNextPath(next, home) as Route);
    },
  });

  return (
    <form {...form.formProps} className="flex flex-col gap-4">
      {form.formError && <FormAlert message={form.formError} />}
      <InputField
        label="Email address"
        type="email"
        autoComplete="email"
        inputMode="email"
        autoCapitalize="none"
        icon={<MailIcon />}
        {...form.field("email")}
      />
      <PasswordField label="Password" autoComplete="current-password" {...form.field("password")} />
      <Checkbox label="Keep me signed in on this device" {...form.checkbox("remember")} />
      <SubmitButton pending={form.pending} pendingLabel="Signing in…">
        Sign in
      </SubmitButton>
    </form>
  );
}
