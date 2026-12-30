/** Menu and category management. The backend accepts these requests from admins only. */
import { api, API_PREFIX } from "@/lib/api";
import type { CategoryInput, MenuItemInput } from "@/lib/schemas";
import { send } from "@/services/auth";
import type { Category, MenuItem } from "@/services/menu";

export type AdminMenuItem = MenuItem & { is_active: boolean };
/** Here `item_count` includes the hidden items. */
export type AdminCategory = Category & { is_active: boolean };

const ITEMS = `${API_PREFIX}/admin/menu`;
const CATEGORIES = `${API_PREFIX}/admin/categories`;
const UPLOAD_TIMEOUT_MS = 60_000;

export function listAdminItems(): Promise<AdminMenuItem[]> {
  return send(() => api.get<AdminMenuItem[]>(ITEMS), {});
}

/** A new item always starts on the menu, so `is_active` is not part of the request. */
export function createItem(item: MenuItemInput): Promise<AdminMenuItem> {
  const body = { ...item, is_active: undefined };
  return send(() => api.post<AdminMenuItem>(ITEMS, body), {});
}

export function updateItem(id: number, item: MenuItemInput): Promise<AdminMenuItem> {
  return send(() => api.put<AdminMenuItem>(`${ITEMS}/${id}`, item), {});
}

/** Hides the item from customers. Old orders keep it. */
export async function deactivateItem(id: number): Promise<void> {
  await send(() => api.delete(`${ITEMS}/${id}`), {});
}

export async function setAvailability(id: number, is_available: boolean): Promise<void> {
  await send(() => api.patch(`${ITEMS}/${id}/availability`, { is_available }), {});
}

export async function uploadItemImage(id: number, file: File): Promise<string | null> {
  const body = new FormData();
  body.append("file", file);
  const { image_url } = await send(
    () =>
      api.post<{ image_url: string | null }>(`${ITEMS}/${id}/image`, body, {
        timeout: UPLOAD_TIMEOUT_MS,
      }),
    {},
  );
  return image_url;
}

export async function listAdminCategories(): Promise<AdminCategory[]> {
  const { items } = await send(() => api.get<{ items: AdminCategory[] }>(CATEGORIES), {});
  return items;
}

/** An update replaces every field, so the ones the form does not show are sent back unchanged. */
export async function saveCategory(input: CategoryInput, current?: AdminCategory): Promise<void> {
  if (!current) {
    await send(() => api.post(CATEGORIES, input), {});
    return;
  }
  const { image_url, is_active } = current;
  await send(() => api.put(`${CATEGORIES}/${current.id}`, { ...input, image_url, is_active }), {});
}

export async function setCategoryActive(id: number, is_active: boolean): Promise<void> {
  await send(() => api.patch(`${CATEGORIES}/${id}/status`, { is_active }), {});
}

export async function deleteCategory(id: number): Promise<void> {
  await send(() => api.delete(`${CATEGORIES}/${id}`), {});
}
