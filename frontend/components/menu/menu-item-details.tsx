"use client";

import Link from "next/link";
import type { ReactNode } from "react";

import { secondaryButton } from "@/components/ui/button-styles";
import { LoadError } from "@/components/ui/load-error";
import { formatPrice } from "@/lib/format";
import { useLoad } from "@/lib/use-load";
import { getMenuItem, type MenuItem } from "@/services/menu";

import { DietaryTags } from "./dietary-tags";
import { FoodImage } from "./food-image";

const SPICE_LEVELS = ["Not spicy", "Mild", "Medium", "Hot"];

export function MenuItemDetails({ id }: { id: string }) {
  const { data: item, error, reload } = useLoad(id, () => getMenuItem(id));

  if (error) return <LoadError message={error} onRetry={reload} />;
  if (item === undefined) return <p className="text-muted">Loading…</p>;
  if (item === null) {
    return (
      <div className="flex flex-col items-start gap-4">
        <h1 className="text-2xl font-extrabold tracking-tight">This dish is not on the menu</h1>
        <p className="text-muted">It may have been removed. Have a look at what we serve now.</p>
        <Link href="/menu" className={secondaryButton}>
          Browse the menu
        </Link>
      </div>
    );
  }

  return (
    <article className="grid gap-6 md:grid-cols-2 md:gap-10">
      <FoodImage
        src={item.image_url}
        alt={item.name}
        sizes="(min-width: 768px) 50vw, 100vw"
        className="aspect-4/3 w-full rounded-3xl"
      />
      <div className="flex flex-col gap-5">
        <div>
          <Link
            href={`/menu?category_id=${item.category.id}`}
            className="rounded text-sm font-bold text-accent"
          >
            {item.category.name}
          </Link>
          <h1 className="mt-1 text-3xl font-extrabold tracking-tight break-words">{item.name}</h1>
          <p className="mt-2 text-xl font-bold tabular-nums">{formatPrice(item.price)}</p>
        </div>
        <p
          className={
            item.is_available ? "font-semibold text-success" : "font-semibold text-warning"
          }
        >
          {item.is_available ? "Available" : "Currently unavailable"}
        </p>
        {item.description && <p className="whitespace-pre-line">{item.description}</p>}
        <Facts item={item} />
        <Dietary item={item} />
        <p className="rounded-xl border border-warning/40 bg-warning/10 p-3.5 text-sm">
          If you have a food allergy, please inform our staff before ordering.
        </p>
      </div>
    </article>
  );
}

function Fact({ name, children }: { name: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-sm text-muted">{name}</dt>
      <dd className="font-semibold">{children}</dd>
    </div>
  );
}

function Facts({ item }: { item: MenuItem }) {
  const { spice_level: spice, preparation_time_minutes: minutes } = item;
  if (spice === null && minutes === null) return null;
  return (
    <dl className="flex flex-wrap gap-x-10 gap-y-3">
      {spice !== null && <Fact name="Spice level">{SPICE_LEVELS[spice]}</Fact>}
      {minutes !== null && <Fact name="Preparation time">About {minutes} minutes</Fact>}
    </dl>
  );
}

function Dietary({ item }: { item: MenuItem }) {
  if (!item.dietary_info_verified) {
    return (
      <p className="text-sm text-muted">
        Dietary information has not been verified. Please ask our staff.
      </p>
    );
  }
  return (
    <div className="flex flex-col gap-3">
      <DietaryTags item={item} />
      <dl className="flex flex-col gap-3">
        {item.ingredients && <Fact name="Ingredients">{item.ingredients}</Fact>}
        {item.allergens && <Fact name="Allergens">{item.allergens}</Fact>}
      </dl>
    </div>
  );
}
