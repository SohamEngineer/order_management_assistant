import type { MenuItem } from "@/services/menu";

type Dietary = Pick<
  MenuItem,
  "dietary_info_verified" | "is_vegetarian" | "is_vegan" | "is_gluten_free"
>;

/** Only details that an admin has verified are ever shown as facts. */
export function dietaryLabels(item: Dietary) {
  if (!item.dietary_info_verified) return [];
  return [
    item.is_vegetarian && "Vegetarian",
    item.is_vegan && "Vegan",
    item.is_gluten_free && "Gluten free",
  ].filter((label) => typeof label === "string");
}

export function DietaryTags({ item }: { item: Dietary }) {
  const labels = dietaryLabels(item);
  if (labels.length === 0) return null;
  return (
    <ul aria-label="Dietary information" className="flex flex-wrap gap-1.5">
      {labels.map((label) => (
        <li
          key={label}
          className="rounded-md bg-success/10 px-2 py-0.5 text-xs font-bold text-success"
        >
          {label}
        </li>
      ))}
    </ul>
  );
}
