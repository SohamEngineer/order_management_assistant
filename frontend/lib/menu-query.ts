/** The menu filters live in the URL, so links can be shared and the back button works. */
import { MENU_SORTS, type MenuQuery, type MenuSort } from "@/services/menu";

export const MENU_FLAGS = ["vegetarian", "vegan", "gluten_free", "available_only"] as const;

/** Reads the filters from the URL. Values that make no sense are ignored. */
export function readMenuQuery(params: URLSearchParams): MenuQuery {
  const wholeNumber = (name: string) => {
    const value = Number(params.get(name));
    return Number.isInteger(value) && value >= 1 && value <= 10_000 ? value : undefined;
  };
  const price = (name: string) => {
    const value = params.get(name)?.trim() ?? "";
    return /^\d{1,6}(\.\d{1,2})?$/.test(value) ? value : undefined;
  };

  const query: MenuQuery = {
    search: params.get("search")?.trim().slice(0, 100) || undefined,
    category_id: wholeNumber("category_id"),
    min_price: price("min_price"),
    max_price: price("max_price"),
    sort: MENU_SORTS.find((sort): sort is MenuSort => sort === params.get("sort")),
    page: wholeNumber("page"),
  };
  for (const flag of MENU_FLAGS) if (params.get(flag) === "true") query[flag] = true;
  return query;
}

/** The URL after a change. Every change except a page change goes back to page one. */
export function menuUrl(query: MenuQuery, change: MenuQuery = {}) {
  const params = new URLSearchParams();
  for (const [name, value] of Object.entries({ ...query, page: undefined, ...change })) {
    if (value !== undefined && value !== "") params.set(name, String(value));
  }
  if (params.get("page") === "1") params.delete("page");
  const text = params.toString();
  return text ? `/menu?${text}` : "/menu";
}
