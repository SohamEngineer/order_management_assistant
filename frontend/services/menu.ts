/** Public menu requests. No sign in is needed. */
import { isAxiosError } from "axios";

import { api, API_PREFIX } from "@/lib/api";
import { AuthError, send, toAuthError } from "@/services/auth";

export const MENU_SORTS = ["name_asc", "price_asc", "price_desc", "newest"] as const;
export type MenuSort = (typeof MENU_SORTS)[number];

export type MenuItem = {
  id: number;
  name: string;
  slug: string;
  description: string | null;
  price: string;
  image_url: string | null;
  category: { id: number; name: string };
  is_available: boolean;
  spice_level: number | null;
  /** The dietary details are null until an admin has verified them. */
  is_vegetarian: boolean | null;
  is_vegan: boolean | null;
  is_gluten_free: boolean | null;
  dietary_info_verified: boolean;
  ingredients: string | null;
  allergens: string | null;
  preparation_time_minutes: number | null;
};

export type Category = {
  id: number;
  name: string;
  slug: string;
  description: string | null;
  image_url: string | null;
  display_order: number;
  item_count: number;
};

export type MenuPage = {
  items: MenuItem[];
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
};

export type MenuQuery = {
  search?: string;
  category_id?: number;
  min_price?: string;
  max_price?: string;
  vegetarian?: boolean;
  vegan?: boolean;
  gluten_free?: boolean;
  available_only?: boolean;
  sort?: MenuSort;
  page?: number;
};

const PAGE_SIZE = 12;

export async function listMenu(query: MenuQuery): Promise<MenuPage> {
  if (Number(query.min_price ?? 0) > Number(query.max_price ?? Infinity)) {
    throw new AuthError("The lowest price must not be above the highest price.");
  }
  const params = { ...query, page_size: PAGE_SIZE };
  return send(() => api.get<MenuPage>(`${API_PREFIX}/menu`, { params }), {});
}

/** Null when the item does not exist or is hidden from customers. */
export async function getMenuItem(id: string): Promise<MenuItem | null> {
  if (!/^[1-9]\d{0,17}$/.test(id)) return null;
  try {
    return (await api.get<MenuItem>(`${API_PREFIX}/menu/${id}`)).data;
  } catch (error) {
    if (isAxiosError(error) && error.response?.status === 404) return null;
    throw toAuthError(error, {});
  }
}

export async function listCategories(): Promise<Category[]> {
  const { items } = await send(
    () => api.get<{ items: Category[] }>(`${API_PREFIX}/categories`),
    {},
  );
  return items;
}
