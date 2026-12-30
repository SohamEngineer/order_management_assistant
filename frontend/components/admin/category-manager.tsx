"use client";

import { useState } from "react";

import { primaryButton, smallButton } from "@/components/ui/button-styles";
import { ConfirmButton } from "@/components/ui/confirm-button";
import { FormAlert } from "@/components/ui/form-alert";
import { LoadError } from "@/components/ui/load-error";
import { cn } from "@/lib/cn";
import { useAction } from "@/lib/use-action";
import { useLoad } from "@/lib/use-load";
import {
  deleteCategory,
  listAdminCategories,
  setCategoryActive,
  type AdminCategory,
} from "@/services/admin-menu";

import { CategoryForm } from "./category-form";

export function CategoryManager() {
  const { data: categories, error: loadError, reload } = useLoad("categories", listAdminCategories);
  const { pending, error, run } = useAction(reload);
  // undefined shows the list, null the form for a new category.
  const [editing, setEditing] = useState<AdminCategory | null>();
  const [notice, setNotice] = useState("");

  function edit(category: AdminCategory | null) {
    setNotice("");
    setEditing(category);
  }

  if (loadError) return <LoadError message={loadError} onRetry={reload} />;
  if (!categories) return <p className="text-muted">Loading the categories…</p>;

  if (editing !== undefined) {
    return (
      <CategoryForm
        category={editing}
        onSaved={(name) => {
          setEditing(undefined);
          setNotice(`${name} was saved.`);
          reload();
        }}
        onCancel={() => setEditing(undefined)}
      />
    );
  }

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-extrabold tracking-tight">Categories</h1>
        <button type="button" onClick={() => edit(null)} className={primaryButton}>
          Add category
        </button>
      </div>
      <p role="status" className="text-sm font-semibold text-success empty:hidden">
        {notice}
      </p>
      {error && <FormAlert message={error} />}

      {categories.length === 0 ? (
        <p className="text-muted">There are no categories yet.</p>
      ) : (
        <ul className="divide-y divide-border overflow-hidden rounded-2xl border border-border bg-surface">
          {categories.map((category) => (
            <li key={category.id} className="flex flex-wrap items-center gap-x-4 gap-y-3 p-4">
              <div className="min-w-40 flex-1">
                <p className="font-bold break-words">{category.name}</p>
                {category.description && (
                  <p className="text-sm break-words text-muted">{category.description}</p>
                )}
                <p className="text-sm text-muted">
                  Position {category.display_order}, {category.item_count}{" "}
                  {category.item_count === 1 ? "item" : "items"}
                  {!category.is_active && (
                    <span className="font-semibold text-warning">. Hidden with all its items</span>
                  )}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  role="switch"
                  aria-checked={category.is_active}
                  aria-label={`${category.name} is shown on the menu`}
                  disabled={pending}
                  onClick={() => run(() => setCategoryActive(category.id, !category.is_active))}
                  className={cn(smallButton, category.is_active ? "text-success" : "text-warning")}
                >
                  {category.is_active ? "Shown" : "Hidden"}
                </button>
                <button
                  type="button"
                  aria-label={`Edit ${category.name}`}
                  onClick={() => edit(category)}
                  className={smallButton}
                >
                  Edit
                </button>
                <ConfirmButton
                  label="Delete"
                  description={`Delete ${category.name}`}
                  question="Delete it for good?"
                  confirmLabel="Delete"
                  disabled={pending}
                  onConfirm={() => run(() => deleteCategory(category.id))}
                />
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
