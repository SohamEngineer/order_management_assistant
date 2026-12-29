"use client";

import { useState } from "react";

import { FoodImage } from "@/components/menu/food-image";
import { primaryButton, smallButton } from "@/components/ui/button-styles";
import { ConfirmButton } from "@/components/ui/confirm-button";
import { InputField, SelectField } from "@/components/ui/fields";
import { FormAlert } from "@/components/ui/form-alert";
import { SearchIcon } from "@/components/ui/icons";
import { LoadError } from "@/components/ui/load-error";
import { cn } from "@/lib/cn";
import { formatPrice } from "@/lib/format";
import { useAction } from "@/lib/use-action";
import { useLoad } from "@/lib/use-load";
import {
  deactivateItem,
  listAdminCategories,
  listAdminItems,
  setAvailability,
  type AdminMenuItem,
} from "@/services/admin-menu";

import { MenuItemForm } from "./menu-item-form";

type Show = "all" | "active" | "unavailable" | "hidden";

const MATCHES: Record<Show, (item: AdminMenuItem) => boolean> = {
  all: () => true,
  active: (item) => item.is_active,
  unavailable: (item) => item.is_active && !item.is_available,
  hidden: (item) => !item.is_active,
};

export function MenuManager() {
  const items = useLoad("items", listAdminItems);
  const categories = useLoad("categories", listAdminCategories);
  const { pending, error, run } = useAction(items.reload);

  // undefined shows the list, null the form for a new item.
  const [editing, setEditing] = useState<AdminMenuItem | null>();
  const [notice, setNotice] = useState("");
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [show, setShow] = useState<Show>("all");

  function edit(item: AdminMenuItem | null) {
    setNotice("");
    setEditing(item);
    window.scrollTo?.({ top: 0 });
  }

  function close(message = "") {
    setEditing(undefined);
    setNotice(message);
    items.reload(); // also after "Cancel": the item may be saved without its photo
  }

  const failure = items.error ?? categories.error;
  if (failure) {
    return (
      <LoadError
        message={failure}
        onRetry={() => {
          items.reload();
          categories.reload();
        }}
      />
    );
  }
  if (!items.data || !categories.data) return <p className="text-muted">Loading the menu…</p>;

  if (editing !== undefined) {
    return (
      <MenuItemForm
        item={editing}
        categories={categories.data}
        onSaved={(name) => close(`${name} was saved.`)}
        onCancel={() => close()}
      />
    );
  }

  const text = search.trim().toLowerCase();
  const visible = items.data.filter(
    (item) =>
      item.name.toLowerCase().includes(text) &&
      (!category || String(item.category.id) === category) &&
      MATCHES[show](item),
  );

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-extrabold tracking-tight">Menu items</h1>
        <button type="button" onClick={() => edit(null)} className={primaryButton}>
          Add item
        </button>
      </div>
      <p role="status" className="text-sm font-semibold text-success empty:hidden">
        {notice}
      </p>
      {error && <FormAlert message={error} />}

      <div className="grid gap-3 sm:grid-cols-[1fr_12rem_12rem]">
        <InputField
          label="Search by name"
          type="search"
          icon={<SearchIcon />}
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
        <SelectField
          label="Category"
          value={category}
          onChange={(event) => setCategory(event.target.value)}
        >
          <option value="">All</option>
          {categories.data.map(({ id, name }) => (
            <option key={id} value={id}>
              {name}
            </option>
          ))}
        </SelectField>
        <SelectField
          label="Show"
          value={show}
          onChange={(event) => setShow(event.target.value as Show)}
        >
          <option value="all">Everything</option>
          <option value="active">On the menu</option>
          <option value="unavailable">Unavailable now</option>
          <option value="hidden">Hidden</option>
        </SelectField>
      </div>

      {visible.length === 0 ? (
        <p className="text-muted">
          {items.data.length === 0 ? "There are no items yet." : "No items match."}
        </p>
      ) : (
        <ul className="divide-y divide-border overflow-hidden rounded-2xl border border-border bg-surface">
          {visible.map((item) => (
            <li key={item.id} className="flex flex-wrap items-center gap-x-4 gap-y-3 p-4">
              <FoodImage
                src={item.image_url}
                alt=""
                sizes="4rem"
                className="size-14 shrink-0 rounded-lg"
              />
              <div className="min-w-40 flex-1">
                <p className="font-bold break-words">{item.name}</p>
                <p className="text-sm text-muted">
                  {item.category.name}, {formatPrice(item.price)}
                </p>
                <p className="text-sm">
                  {!item.is_active && <span className="font-semibold text-warning">Hidden. </span>}
                  {!item.dietary_info_verified && (
                    <span className="text-muted">Dietary details not verified.</span>
                  )}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {item.is_active && (
                  <button
                    type="button"
                    role="switch"
                    aria-checked={item.is_available}
                    aria-label={`${item.name} is available`}
                    disabled={pending}
                    onClick={() => run(() => setAvailability(item.id, !item.is_available))}
                    className={cn(smallButton, item.is_available ? "text-success" : "text-warning")}
                  >
                    {item.is_available ? "Available" : "Unavailable"}
                  </button>
                )}
                <button
                  type="button"
                  aria-label={`Edit ${item.name}`}
                  onClick={() => edit(item)}
                  className={smallButton}
                >
                  Edit
                </button>
                {item.is_active && (
                  <ConfirmButton
                    label="Hide"
                    description={`Hide ${item.name}`}
                    question="Hide it from customers?"
                    confirmLabel="Hide"
                    disabled={pending}
                    onConfirm={() => run(() => deactivateItem(item.id))}
                  />
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
