"use client";

import { useState } from "react";

import { secondaryButton } from "@/components/ui/button-styles";
import { Checkbox, InputField, SelectField, TextAreaField } from "@/components/ui/fields";
import { FormAlert } from "@/components/ui/form-alert";
import { SubmitButton } from "@/components/ui/submit-button";
import { menuItemSchema } from "@/lib/schemas";
import { useForm } from "@/lib/use-form";
import {
  createItem,
  updateItem,
  uploadItemImage,
  type AdminCategory,
  type AdminMenuItem,
} from "@/services/admin-menu";
import { AuthError } from "@/services/auth";

import { ImageField } from "./image-field";

const yesNo = (value: boolean | null | undefined) =>
  value === true ? "yes" : value === false ? "no" : "";

function initialValues(item: AdminMenuItem | null) {
  return {
    name: item?.name ?? "",
    description: item?.description ?? "",
    price: item?.price ?? "",
    category_id: item ? String(item.category.id) : "",
    is_available: item?.is_available ?? true,
    is_active: item?.is_active ?? true,
    is_vegetarian: yesNo(item?.is_vegetarian),
    is_vegan: yesNo(item?.is_vegan),
    is_gluten_free: yesNo(item?.is_gluten_free),
    spice_level: item?.spice_level?.toString() ?? "",
    ingredients: item?.ingredients ?? "",
    allergens: item?.allergens ?? "",
    dietary_info_verified: item?.dietary_info_verified ?? false,
    preparation_time_minutes: item?.preparation_time_minutes?.toString() ?? "",
  };
}

type Props = {
  /** Null adds a new item. */
  item: AdminMenuItem | null;
  categories: AdminCategory[];
  onSaved: (name: string) => void;
  onCancel: () => void;
};

export function MenuItemForm({ item, categories, onSaved, onCancel }: Props) {
  // Set as soon as the server has the item, so a second try never creates it twice.
  const [saved, setSaved] = useState(item);
  const [photo, setPhoto] = useState<File | null>(null);
  const form = useForm({
    initialValues: initialValues(item),
    schema: menuItemSchema,
    onSubmit: async (input) => {
      const result = saved ? await updateItem(saved.id, input) : await createItem(input);
      setSaved(result);
      if (photo) {
        try {
          await uploadItemImage(result.id, photo);
        } catch (error) {
          const reason = error instanceof AuthError ? error.message : "Please try again.";
          throw new AuthError(`The item was saved, but the photo was not. ${reason}`);
        }
      }
      onSaved(result.name);
    },
  });

  /** New ingredients or allergens must be checked again before customers may rely on them. */
  function recheck(name: "ingredients" | "allergens") {
    const props = form.field(name);
    return {
      ...props,
      onChange: (event: { target: { value: string } }) => {
        props.onChange(event);
        form.setValue("dietary_info_verified", false);
      },
    };
  }

  return (
    <form {...form.formProps} className="flex max-w-3xl flex-col gap-8">
      <h1 className="text-2xl font-extrabold tracking-tight">
        {saved ? `Edit ${saved.name}` : "Add a menu item"}
      </h1>
      {form.formError && <FormAlert message={form.formError} />}

      <fieldset className="grid gap-4 sm:grid-cols-2">
        <legend className="mb-4 text-lg font-bold">Item</legend>
        <InputField label="Name" className="sm:col-span-2" {...form.field("name")} />
        <SelectField label="Category" {...form.field("category_id")}>
          <option value="">Choose…</option>
          {categories.map((category) => (
            <option key={category.id} value={category.id}>
              {category.name}
              {category.is_active ? "" : " (hidden)"}
            </option>
          ))}
        </SelectField>
        <InputField label="Price" inputMode="decimal" {...form.field("price")} />
        <TextAreaField
          label="Description (optional)"
          className="sm:col-span-2"
          {...form.field("description")}
        />
        <SelectField label="Spice level (optional)" {...form.field("spice_level")}>
          <option value="">Not set</option>
          <option value="0">Not spicy</option>
          <option value="1">Mild</option>
          <option value="2">Medium</option>
          <option value="3">Hot</option>
        </SelectField>
        <InputField
          label="Preparation minutes (optional)"
          inputMode="numeric"
          {...form.field("preparation_time_minutes")}
        />
        <Checkbox label="Available to order now" {...form.checkbox("is_available")} />
        {saved && <Checkbox label="Shown on the menu" {...form.checkbox("is_active")} />}
      </fieldset>

      <ImageField current={saved?.image_url ?? null} file={photo} onChange={setPhoto} />

      <fieldset className="grid gap-4 sm:grid-cols-3">
        <legend className="mb-1 text-lg font-bold">Dietary details</legend>
        <p className="text-sm text-muted sm:col-span-3">
          Customers see these only after you mark them as verified.
        </p>
        {(
          [
            ["is_vegetarian", "Vegetarian"],
            ["is_vegan", "Vegan"],
            ["is_gluten_free", "Gluten free"],
          ] as const
        ).map(([name, label]) => (
          <SelectField key={name} label={label} {...form.field(name)}>
            <option value="">Not checked</option>
            <option value="yes">Yes</option>
            <option value="no">No</option>
          </SelectField>
        ))}
        <TextAreaField
          label="Ingredients (optional)"
          className="sm:col-span-3"
          {...recheck("ingredients")}
        />
        <InputField
          label="Allergens (optional)"
          className="sm:col-span-3"
          {...recheck("allergens")}
        />
        <div className="sm:col-span-3">
          <Checkbox
            label="I have verified these dietary details"
            {...form.checkbox("dietary_info_verified")}
          />
        </div>
      </fieldset>

      <div className="flex flex-col gap-3 sm:flex-row">
        <div className="sm:w-56">
          <SubmitButton pending={form.pending} pendingLabel="Saving…">
            Save item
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
