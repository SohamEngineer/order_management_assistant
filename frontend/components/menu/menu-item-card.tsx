import Link from "next/link";

import { formatPrice } from "@/lib/format";
import type { MenuItem } from "@/services/menu";

import { DietaryTags } from "./dietary-tags";
import { FoodImage } from "./food-image";

export function MenuItemCard({ item }: { item: MenuItem }) {
  return (
    <Link
      href={`/menu/${item.id}`}
      className="group flex h-full flex-col overflow-hidden rounded-2xl border border-border bg-surface transition hover:border-accent"
    >
      <FoodImage
        src={item.image_url}
        alt=""
        sizes="(min-width: 1024px) 18rem, (min-width: 640px) 45vw, 100vw"
        className="aspect-4/3 w-full"
      />
      <div className="flex flex-1 flex-col gap-2 p-4">
        <div className="flex items-start justify-between gap-3">
          <h2 className="font-bold break-words transition group-hover:text-accent">{item.name}</h2>
          <p className="font-bold tabular-nums">{formatPrice(item.price)}</p>
        </div>
        {item.description && <p className="line-clamp-2 text-sm text-muted">{item.description}</p>}
        <DietaryTags item={item} />
        <p className="mt-auto text-sm text-muted">
          {item.is_available ? (
            item.category.name
          ) : (
            <span className="font-semibold text-warning">Currently unavailable</span>
          )}
        </p>
      </div>
    </Link>
  );
}
