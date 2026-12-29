import type { AdminCategory, AdminMenuItem } from "@/services/admin-menu";

export const soup: AdminMenuItem = {
  id: 1,
  name: "Tomato Soup",
  slug: "tomato-soup",
  description: null,
  price: "4.50",
  image_url: null,
  category: { id: 1, name: "Starters" },
  is_available: true,
  is_active: true,
  spice_level: null,
  is_vegetarian: null,
  is_vegan: null,
  is_gluten_free: null,
  dietary_info_verified: false,
  ingredients: null,
  allergens: null,
  preparation_time_minutes: null,
};

export const verifiedSoup: AdminMenuItem = {
  ...soup,
  is_vegetarian: true,
  is_vegan: false,
  dietary_info_verified: true,
  ingredients: "tomato, cream",
  allergens: "milk",
};

export const starters: AdminCategory = {
  id: 1,
  name: "Starters",
  slug: "starters",
  description: null,
  image_url: "https://images.example.com/starters.webp",
  display_order: 0,
  item_count: 2,
  is_active: true,
};
