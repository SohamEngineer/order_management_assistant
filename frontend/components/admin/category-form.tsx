"use client";

import { secondaryButton } from "@/components/ui/button-styles";
import { InputField, TextAreaField } from "@/components/ui/fields";
import { FormAlert } from "@/components/ui/form-alert";
import { SubmitButton } from "@/components/ui/submit-button";
import { categorySchema } from "@/lib/schemas";
import { useForm } from "@/lib/use-form";
import { saveCategory, type AdminCategory } from "@/services/admin-menu";

type Props = {
  /** Null adds a new category. */
  category: AdminCategory | null;
  onSaved: (name: string) => void;
  onCancel: () => void;
};

export function CategoryForm({ category, onSaved, onCancel }: Props) {
  const form = useForm({
    initialValues: {
      name: category?.name ?? "",
      description: category?.description ?? "",
      display_order: String(category?.display_order ?? 0),
    },
    schema: categorySchema,
    onSubmit: async (input) => {
      await saveCategory(input, category ?? undefined);
      onSaved(input.name);
    },
  });

  return (
    <form {...form.formProps} className="flex max-w-xl flex-col gap-4">
      <h1 className="text-2xl font-extrabold tracking-tight">
        {category ? `Edit ${category.name}` : "Add a category"}
      </h1>
      {form.formError && <FormAlert message={form.formError} />}
      <InputField label="Name" {...form.field("name")} />
      <TextAreaField label="Description (optional)" {...form.field("description")} />
      <div>
        <InputField label="Position" inputMode="numeric" {...form.field("display_order")} />
        <p className="mt-1.5 text-sm text-muted">Categories with a lower number come first.</p>
      </div>
      <div className="flex flex-col gap-3 sm:flex-row">
        <div className="sm:w-56">
          <SubmitButton pending={form.pending} pendingLabel="Saving…">
            Save category
          </SubmitButton>
        </div>
        <button
          type="button"
          onClick={onCancel}
          disabled={form.pending}
          className={secondaryButton}
        >
          Cancel
        </button>
      </div>
    </form>
  );
}
