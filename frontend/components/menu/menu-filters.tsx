"use client";

import { useState } from "react";

import { Checkbox, SelectField } from "@/components/ui/fields";
import { ChevronDownIcon, SearchIcon } from "@/components/ui/icons";
import { cn } from "@/lib/cn";
import { MENU_FLAGS } from "@/lib/menu-query";
import type { Category, MenuQuery, MenuSort } from "@/services/menu";

import { FilterInput } from "./filter-input";

const SORT_LABELS: Record<MenuSort, string> = {
  name_asc: "Name, A to Z",
  price_asc: "Price, low to high",
  price_desc: "Price, high to low",
  newest: "Newest first",
};

const FLAG_LABELS: Record<(typeof MENU_FLAGS)[number], string> = {
  vegetarian: "Vegetarian",
  vegan: "Vegan",
  gluten_free: "Gluten free",
  available_only: "Available now",
};

type Props = {
  query: MenuQuery;
  categories: Category[];
  onChange: (change: MenuQuery, typing?: boolean) => void;
};

export function MenuFilters({ query, categories, onChange }: Props) {
  const active =
    MENU_FLAGS.filter((flag) => query[flag]).length +
    Number(Boolean(query.min_price)) +
    Number(Boolean(query.max_price));
  // Only the starting state: later the visitor decides.
  const [startOpen] = useState(active > 0);

  return (
    <section aria-label="Filters" className="flex flex-col gap-4">
      <div className="grid gap-3 sm:grid-cols-[1fr_14rem]">
        <FilterInput
          label="Search the menu"
          type="search"
          maxLength={100}
          icon={<SearchIcon />}
          value={query.search ?? ""}
          onCommit={(search) => onChange({ search }, true)}
        />
        <SelectField
          label="Sort by"
          value={query.sort ?? "name_asc"}
          onChange={(event) => onChange({ sort: event.target.value as MenuSort })}
        >
          {Object.entries(SORT_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </SelectField>
      </div>

      {categories.length > 0 && (
        <div role="group" aria-label="Category" className="flex flex-wrap gap-2">
          {[{ id: undefined, name: "All" }, ...categories].map(({ id, name }) => (
            <button
              key={id ?? "all"}
              type="button"
              aria-pressed={query.category_id === id}
              onClick={() => onChange({ category_id: id })}
              className={cn(
                "rounded-full border border-border bg-surface px-4 py-2 text-sm font-semibold transition hover:border-accent",
                "aria-pressed:border-indigo-600 aria-pressed:bg-indigo-600 aria-pressed:text-white",
              )}
            >
              {name}
            </button>
          ))}
        </div>
      )}

      <details className="group" open={startOpen}>
        <summary className="flex w-fit cursor-pointer list-none items-center gap-1.5 rounded-lg text-sm font-bold text-accent [&::-webkit-details-marker]:hidden">
          Price and dietary filters{active > 0 && ` (${active})`}
          <ChevronDownIcon className="size-4 transition group-open:rotate-180" />
        </summary>
        <div className="mt-3 flex flex-col gap-4 lg:flex-row lg:items-center lg:gap-8">
          <div className="grid grid-cols-2 gap-3 lg:w-80">
            <FilterInput
              label="Lowest price"
              type="number"
              inputMode="decimal"
              min={0}
              step="0.01"
              value={query.min_price ?? ""}
              onCommit={(min_price) => onChange({ min_price }, true)}
            />
            <FilterInput
              label="Highest price"
              type="number"
              inputMode="decimal"
              min={0}
              step="0.01"
              value={query.max_price ?? ""}
              onCommit={(max_price) => onChange({ max_price }, true)}
            />
          </div>
          <div className="flex flex-wrap gap-x-6 gap-y-3">
            {MENU_FLAGS.map((flag) => (
              <Checkbox
                key={flag}
                label={FLAG_LABELS[flag]}
                checked={query[flag] ?? false}
                onChange={(event) => onChange({ [flag]: event.target.checked || undefined })}
              />
            ))}
          </div>
        </div>
      </details>
    </section>
  );
}
